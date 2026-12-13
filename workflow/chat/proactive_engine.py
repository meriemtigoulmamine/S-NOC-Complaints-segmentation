"""
Proactive alert engine: periodically scans the SNOC database for anomalies and
pushes alert events to connected chat users through in-process asyncio queues.
Also builds the daily welcome summary shown when a user connects.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from workflow.chat.database import SessionLocal
from workflow.chat.snoc_service import get_kpis, get_escalations, get_account_stats

# Alert if an animator sends more than 10 operations in one hour.
ANIMATOR_THRESHOLD = 10
# Alert when more than 5 escalations are pending.
ESCALATION_THRESHOLD = 5
# Alert when the AI success rate drops below 80%.
SUCCESS_RATE_THRESHOLD = 80.0

# user_id -> unbounded in-process queue; one queue per connected frontend user.
active_connections: dict[str, asyncio.Queue] = {}


def register_user(user_id: str) -> asyncio.Queue:
    # Create and store a queue for a newly connected user; returns it for the WS handler.
    q: asyncio.Queue = asyncio.Queue()
    active_connections[user_id] = q
    return q


def unregister_user(user_id: str):
    # Remove the user's queue on disconnect (best-effort pop).
    active_connections.pop(user_id, None)


async def broadcast_event(user_id: str, event: dict):
    # Push a single event to one user's queue (no-op if the user is offline).
    q = active_connections.get(user_id)
    if q:
        await q.put(event)


async def broadcast_all(event: dict):
    # Fan out an event to every connected user's queue.
    for q in active_connections.values():
        await q.put(event)


def analyze(db: Session) -> list[dict]:
    # One DB scan producing the current alert list (anomalies, KPI warnings, locked accounts).
    events: list[dict] = []
    now = datetime.now(timezone.utc)
    one_hour_ago = now - timedelta(hours=1)

    from workflow.chat.models import SNOCOperation, User
    from sqlalchemy import func

    try:
        # Count operations per animator over the last hour.
        ops_per_animator = (
            db.query(
                SNOCOperation.performed_by,
                func.count(SNOCOperation.id),
            )
            .filter(SNOCOperation.created_at >= one_hour_ago)
            .group_by(SNOCOperation.performed_by)
            .all()
        )
        # Ignore system/workflow actors; alert only real animators above the threshold.
        for animator, count in ops_per_animator:
            if animator and count > ANIMATOR_THRESHOLD and animator != "system" and animator != "workflow":
                events.append({
                    "type": "alert",
                    "icon": "alert-triangle",
                    "title": "Activité anormale détectée",
                    "message": f"**{animator}** a envoyé **{count} requêtes** dans la dernière heure",
                    "time": now.isoformat(),
                })
    except Exception:
        pass

    try:
        # Compare today's KPIs against the thresholds (success rate, pending escalations).
        kpis = get_kpis(db)
        if kpis["ai_success_rate"] < SUCCESS_RATE_THRESHOLD:
            events.append({
                "type": "warning",
                "icon": "trending-down",
                "title": "Taux de succès IA en baisse",
                "message": f"Taux de succès IA à **{kpis['ai_success_rate']}%** (seuil: {SUCCESS_RATE_THRESHOLD}%)",
                "time": now.isoformat(),
            })
        if kpis["pending_escalations"] > ESCALATION_THRESHOLD:
            events.append({
                "type": "warning",
                "icon": "alert-circle",
                "title": "Nombre élevé d'escalades",
                "message": f"**{kpis['pending_escalations']} escalades** en attente de traitement",
                "time": now.isoformat(),
            })
    except Exception:
        pass

    try:
        # Locked-account info event whenever at least one account is locked.
        stats = get_account_stats(db)
        if stats["locked"] > 0:
            events.append({
                "type": "info",
                "icon": "lock",
                "title": "Comptes verrouillés",
                "message": f"**{stats['locked']} comptes** sont actuellement verrouillés sur {stats['total']}",
                "time": now.isoformat(),
            })
    except Exception:
        pass

    return events


def generate_welcome_summary(db: Session, user_name: str) -> str:
    # Builds the personalized daily summary message shown to a user on connect.
    now = datetime.now(timezone.utc)
    hour = now.hour
    # Time-of-day French greeting: Bonjour (6-12), Bon après-midi (12-18), Bonsoir otherwise.
    greeting = "Bonjour"
    if 6 <= hour < 12:
        greeting = "Bonjour"
    elif 12 <= hour < 18:
        greeting = "Bon après-midi"
    elif 18 <= hour < 22:
        greeting = "Bonsoir"
    else:
        greeting = "Bonsoir"

    try:
        # Data-driven summary; on any DB error fall back to a plain welcome line below.
        kpis = get_kpis(db)
        stats = get_account_stats(db)
        es = get_escalations(db)

        lines = [f"{greeting} **{user_name}** ! \n"]
        lines.append(f"**Résumé du {now.strftime('%d/%m/%Y')} :**\n")
        lines.append(f"**{kpis['emails_today']}** emails traités (taux de succès IA : **{kpis['ai_success_rate']}%**)")
        lines.append(f"**{kpis['operations_today']}** opérations effectuées")
        lines.append(f"**{stats['locked']}** comptes verrouillés sur **{stats['total']}**")
        lines.append(f"**{kpis['pending_escalations']}** escalades en attente\n")

        if es:
            lines.append("**Escalades en attente :**")
            for e in es[:3]:
                reason = (e.get("details") or {}).get("reason", "Non spécifié")
                pos = e.get("pos_code") or "\u2014"
                lines.append(f"  \u2022 POS {pos} : {reason}")
            if len(es) > 3:
                lines.append(f"  ... et {len(es) - 3} autres")

        # Reuse analyze() to append a short alert section (max 2 events).
        events = analyze(db)
        if events:
            lines.append("\n**Alertes :**")
            for ev in events[:2]:
                icon = "\U0001f534" if ev["type"] == "alert" else "\U0001f7e1"
                lines.append(f"  {icon} {ev['message']}")

        return "\n".join(lines)
    except Exception:
        parts = [f"{greeting} **{user_name}** ! "]
        parts.append("\nBienvenue sur la plateforme SNOC. Tapez une question pour commencer.")
        return "\n".join(parts)


async def periodic_analysis():
    # Runs forever: every 300 seconds, analyze the DB and broadcast all alerts to connected users.
    while True:
        await asyncio.sleep(300)
        try:
            db = SessionLocal()
            try:
                events = analyze(db)
                for ev in events:
                    await broadcast_all(ev)
            finally:
                db.close()
        except Exception:
            pass
