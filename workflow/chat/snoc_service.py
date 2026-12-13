"""
Read-only query helpers for the SNOC database used by the chat assistant tools
and the proactive engine. All functions take an existing SQLAlchemy Session.
"""

from __future__ import annotations

import hashlib
import secrets
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from workflow.chat.models import SNOCAccount, SNOCOperation


def get_account_by_pos_code(db: Session, pos_code: str) -> Optional[SNOCAccount]:
    # Exact match lookup on the unique 8-digit POS code.
    return db.query(SNOCAccount).filter(SNOCAccount.pos_code == pos_code).first()


def get_account_stats(db: Session) -> dict:
    # Counts by status: total, active ("unlocked" in the UI) and locked.
    total = db.query(SNOCAccount).count()
    unlocked = db.query(SNOCAccount).filter(SNOCAccount.status == "active").count()
    locked = db.query(SNOCAccount).filter(SNOCAccount.status == "locked").count()
    return {"total": total, "unlocked": unlocked, "locked": locked}


def get_recent_operations(db: Session, limit: int = 10) -> list[SNOCOperation]:
    # Newest operations first, optionally limited.
    return (
        db.query(SNOCOperation)
        .order_by(SNOCOperation.created_at.desc())
        .limit(limit)
        .all()
    )


def get_escalations(db: Session, status: list[str] | None = None) -> list[dict]:
    # Escalation alerts are stored as SNOCOperation rows with operation_type == "escalation";
    # the account is eager-loaded so pos_code can be exposed on each result.
    from sqlalchemy.orm import joinedload
    query = (
        db.query(SNOCOperation)
        .options(joinedload(SNOCOperation.account))
        .filter(SNOCOperation.operation_type == "escalation")
    )
    if status:
        query = query.filter(SNOCOperation.status.in_(status))
    ops = query.order_by(SNOCOperation.created_at.desc()).all()
    result = []
    for op in ops:
        details = op.details or {}
        email_id = details.get("email_id")
        result.append({
            "id": str(op.id),
            "account_id": op.account_id,
            "operation_type": op.operation_type,
            "details": details,
            "performed_by": op.performed_by,
            "status": op.status,
            "created_at": op.created_at,
            "pos_code": op.account.pos_code if op.account else None,
            "reason": details.get("reason"),
            "email_id": email_id,
        })
    return result


def get_operations_by_type(db: Session) -> list[dict]:
    # Grouped counts per operation type (e.g. vpn, otp, unlock, escalation).
    from sqlalchemy import func
    rows = (
        db.query(SNOCOperation.operation_type, func.count(SNOCOperation.id))
        .group_by(SNOCOperation.operation_type)
        .all()
    )
    return [{"name": r[0], "count": r[1]} for r in rows]


def get_kpis(db: Session) -> dict:
    from datetime import datetime, timezone, timedelta
    from sqlalchemy import func

    # Time window boundaries (UTC): today, yesterday, and the last 30 days.
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow = today + timedelta(days=1)
    yesterday_start = today - timedelta(days=1)
    last_month_start = today - timedelta(days=30)
    last_month_end = today

    # "Emails processed" is approximated by the number of operations in the window.
    ops_today = db.query(SNOCOperation).filter(
        SNOCOperation.created_at >= today,
        SNOCOperation.created_at < tomorrow,
    ).count()

    failed_today = db.query(SNOCOperation).filter(
        SNOCOperation.created_at >= today,
        SNOCOperation.created_at < tomorrow,
        SNOCOperation.status == "failed",
    ).count()

    ops_yesterday = db.query(SNOCOperation).filter(
        SNOCOperation.created_at >= yesterday_start,
        SNOCOperation.created_at < today,
    ).count()

    failed_yesterday = db.query(SNOCOperation).filter(
        SNOCOperation.created_at >= yesterday_start,
        SNOCOperation.created_at < today,
        SNOCOperation.status == "failed",
    ).count()

    ops_last_month = db.query(SNOCOperation).filter(
        SNOCOperation.created_at >= last_month_start,
        SNOCOperation.created_at < last_month_end,
    ).count()

    failed_last_month = db.query(SNOCOperation).filter(
        SNOCOperation.created_at >= last_month_start,
        SNOCOperation.created_at < last_month_end,
        SNOCOperation.status == "failed",
    ).count()

    # Pending escalations = escalation operations still carrying status "escalated".
    escalations = db.query(SNOCOperation).filter(
        SNOCOperation.operation_type == "escalation",
        SNOCOperation.status == "escalated",
    ).count()

    # Success rate = non-failed operations / total operations today; 100% when there is no data.
    succeeded = ops_today - failed_today
    operations_today = succeeded

    success_rate = ((ops_today - failed_today) / ops_today * 100) if ops_today > 0 else 100.0

    return {
        "emails_today": ops_today,
        "ai_success_rate": round(success_rate, 1),
        "operations_today": operations_today,
        "pending_escalations": escalations,
        "emails_yesterday": ops_yesterday,
        "emails_last_month": ops_last_month,
        "operations_yesterday": succeeded,
        "operations_last_month": ops_last_month - failed_last_month,
        "success_rate_yesterday": round(((ops_yesterday - failed_yesterday) / ops_yesterday * 100) if ops_yesterday > 0 else 0.0, 1),
        "success_rate_last_month": round(((ops_last_month - failed_last_month) / ops_last_month * 100) if ops_last_month > 0 else 0.0, 1),
    }
