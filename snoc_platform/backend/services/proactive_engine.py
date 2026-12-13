"""
Proactive alert engine for the chat panel.

Detects abnormal activity (per-animator volume, low AI success rate, many
pending escalations, locked accounts) and pushes events to connected chat
clients via SSE queues. Also generates the daily welcome summary.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from database import SessionLocal
from services.snoc_service import get_kpis, get_escalations, get_account_stats

# Alert thresholds
# ANIMATOR_THRESHOLD: operations per animator per hour before an alert
# ESCALATION_THRESHOLD: pending escalations before a warning
# SUCCESS_RATE_THRESHOLD: AI success rate below this triggers a warning
ANIMATOR_THRESHOLD = 10
ESCALATION_THRESHOLD = 5
SUCCESS_RATE_THRESHOLD = 80.0

# user_id -> asyncio.Queue of events to deliver over SSE
active_connections: dict[str, asyncio.Queue] = {}


def register_user(user_id: str) -> asyncio.Queue:
    # Create a per-user event queue for their SSE stream
    q: asyncio.Queue = asyncio.Queue()
    active_connections[user_id] = q
    return q


def unregister_user(user_id: str):
    # Remove the user when their SSE connection closes
    active_connections.pop(user_id, None)


async def broadcast_event(user_id: str, event: dict):
    # Push a single event to one user (no-op if the user has no connection)
    q = active_connections.get(user_id)
    if q:
        await q.put(event)


async def broadcast_all(event: dict):
    # Push an event to every connected user
    for q in active_connections.values():
        await q.put(event)


def analyze(db: Session) -> list[dict]:
    # Compute alerts from the last hour of operations + current KPIs
    events: list[dict] = []
    now = datetime.now(timezone.utc)
    one_hour_ago = now - timedelta(hours=1)

    from models import SNOCOperation, User
    from sqlalchemy import func

    try:
        # 1) Unusual per-animator request volume in the last hour
        ops_per_animator = (
            db.query(
                SNOCOperation.performed_by,
                func.count(SNOCOperation.id),
            )
            .filter(SNOCOperation.created_at >= one_hour_ago)
            .group_by(SNOCOperation.performed_by)
            .all()
        )
        for animator, count in ops_per_animator:
            # Skip system/workflow actors; only humans trigger this alert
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
        # 2) AI success rate below threshold / too many pending escalations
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
        # 3) Any currently locked accounts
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
    # Greeting depends on the time of day (all French user-facing strings)
    now = datetime.now(timezone.utc)
    hour = now.hour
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
        # Assemble the daily summary from KPIs, account stats, and escalations
        kpis = get_kpis(db)
        stats = get_account_stats(db)
        es = get_escalations(db)

        lines = [f"{greeting} **{user_name}** ! 👋\n"]
        lines.append(f"**Résumé du {now.strftime('%d/%m/%Y')} :**\n")
        lines.append(f"📧 **{kpis['emails_today']}** emails traités (taux de succès IA : **{kpis['ai_success_rate']}%**)")
        lines.append(f"⚙️ **{kpis['operations_today']}** opérations effectuées")
        lines.append(f"🔒 **{stats['locked']}** comptes verrouillés sur **{stats['total']}**")
        lines.append(f"⚠️ **{kpis['pending_escalations']}** escalades en attente\n")

        # List the first 3 pending escalations
        if es:
            lines.append("**Escalades en attente :**")
            for e in es[:3]:
                reason = (e.get("details") or {}).get("reason", "Non spécifié")
                pos = e.get("pos_code") or "—"
                lines.append(f"  • POS {pos} : {reason}")
            if len(es) > 3:
                lines.append(f"  ... et {len(es) - 3} autres")

        # Include the top proactive alerts
        events = analyze(db)
        if events:
            lines.append("\n**Alertes :**")
            for ev in events[:2]:
                lines.append(f"  {'🔴' if ev['type'] == 'alert' else '🟡'} {ev['message']}")

        return "\n".join(lines)
    except Exception:
        # Fallback greeting if any data call fails
        parts = [f"{greeting} **{user_name}** ! 👋"]
        parts.append("\nBienvenue sur la plateforme SNOC. Tapez une question pour commencer.")
        return "\n".join(parts)


async def periodic_analysis():
    # Background loop: every 5 minutes recompute alerts and broadcast them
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
