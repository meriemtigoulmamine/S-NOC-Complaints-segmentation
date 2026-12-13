"""
Business logic for the mock SNOC platform.

Implements the operations exposed by the routers (VPN create, unlock, OTP
update, password reset, lock, escalations) plus the read models used by the
dashboard (KPIs, accounts with details, stats). Default passwords follow the
format Snoc{pos_code}@{8 random hex chars} and are stored as SHA-256 hashes.
"""

from __future__ import annotations

import hashlib
import secrets
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from models import SNOCAccount, SNOCOperation


def _validate_pos_code(pos_code: str) -> Optional[str]:
    # Returns an error message if the POS code is missing/blank, else None
    if not pos_code or not pos_code.strip():
        return "Le code POS est requis et ne peut pas être vide"
    return None


def _hash_password(password: str) -> str:
    # SHA-256 hex digest (documented as a mock; production should use bcrypt/argon2)
    return hashlib.sha256(password.encode()).hexdigest()


def _generate_default_password(pos_code: str) -> str:
    # Format: Snoc{pos_code}@{8 hex chars} (token_hex(4) = 8 hex digits)
    random_part = secrets.token_hex(4)
    return f"Snoc{pos_code}@{random_part}"


def get_account_by_pos_code(db: Session, pos_code: str) -> Optional[SNOCAccount]:
    return db.query(SNOCAccount).filter(SNOCAccount.pos_code == pos_code).first()


def create_account(
    db: Session,
    pos_code: str,
    pos_name: str,
    region: str,
    phone: Optional[str] = None,
    email: Optional[str] = None,
    password: Optional[str] = None,
) -> SNOCAccount:
    # Persist a new account; hash the password only if one was provided
    account = SNOCAccount(
        pos_code=pos_code,
        pos_name=pos_name,
        region=region,
        phone=phone,
        email=email,
        password_hash=_hash_password(password) if password else None,
    )
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


def log_operation(
    db: Session,
    account_id: UUID,
    operation_type: str,
    status: str,
    details: Optional[dict] = None,
    performed_by: str = "system",
) -> SNOCOperation:
    # Append a row to the snoc_operations audit log
    op = SNOCOperation(
        account_id=account_id,
        operation_type=operation_type,
        status=status,
        details=details,
        performed_by=performed_by,
    )
    db.add(op)
    db.commit()
    db.refresh(op)
    return op


def execute_vpn(db: Session, pos_code: str, pos_name: str, region: str, phone: Optional[str] = None, email: Optional[str] = None, performed_by: str = "system") -> dict:
    # VPN creation: validates the code, rejects duplicates, creates the account
    # with a generated default password, and records the operation
    error = _validate_pos_code(pos_code)
    if error:
        return {"success": False, "message": error}

    existing = get_account_by_pos_code(db, pos_code)
    if existing:
        return {"success": False, "message": f"Le compte {pos_code} existe déjà"}

    default_password = _generate_default_password(pos_code)
    account = create_account(db, pos_code, pos_name, region, phone, email, default_password)
    log_operation(db, account.id, "vpn_create", "success", {"region": region}, performed_by=performed_by)
    return {"success": True, "message": f"Compte VPN créé pour le POS {pos_code}. Mot de passe par défaut : {default_password}"}


def unlock_account(db: Session, pos_code: str, region: str = "", performed_by: str = "system") -> dict:
    # Only a locked account can be unlocked
    error = _validate_pos_code(pos_code)
    if error:
        return {"success": False, "message": error}

    account = get_account_by_pos_code(db, pos_code)
    if not account:
        return {"success": False, "message": f"Compte {pos_code} introuvable"}

    if account.status != "locked":
        return {"success": False, "message": f"Le compte {pos_code} n'est pas verrouillé (statut : {account.status})"}

    account.status = "active"
    db.commit()
    log_operation(db, account.id, "unlock", "success", {"region": region}, performed_by=performed_by)
    return {"success": True, "message": f"Compte {pos_code} déverrouillé"}


def update_otp(db: Session, pos_code: str, otp_number: str, performed_by: str = "system") -> dict:
    # The OTP number is stored on the account's phone field
    error = _validate_pos_code(pos_code)
    if error:
        return {"success": False, "message": error}

    account = get_account_by_pos_code(db, pos_code)
    if not account:
        return {"success": False, "message": f"Compte {pos_code} introuvable"}

    old_phone = account.phone
    account.phone = otp_number
    db.commit()
    log_operation(db, account.id, "otp_update", "success", {"old_phone": old_phone, "new_phone": otp_number}, performed_by=performed_by)
    return {"success": True, "message": f"Numéro OTP mis à jour pour le POS {pos_code}"}


def reset_password(db: Session, pos_code: str, email: Optional[str] = None, performed_by: str = "system") -> dict:
    # Generate a fresh default password, store its SHA-256 hash, and log both
    # hashes in the operation details
    error = _validate_pos_code(pos_code)
    if error:
        return {"success": False, "message": error}

    account = get_account_by_pos_code(db, pos_code)
    if not account:
        return {"success": False, "message": f"Compte {pos_code} introuvable"}

    old_hash = account.password_hash
    new_password = _generate_default_password(pos_code)
    new_hash = _hash_password(new_password)
    account.password_hash = new_hash
    db.commit()
    log_operation(db, account.id, "password_reset", "success", {
        "email": email,
        "old_password_hash": old_hash,
        "new_password_hash": new_hash,
    }, performed_by=performed_by)
    return {"success": True, "message": f"Mot de passe réinitialisé pour le POS {pos_code}. Nouveau mot de passe : {new_password}"}


def lock_account(db: Session, pos_code: str, performed_by: str = "system") -> dict:
    error = _validate_pos_code(pos_code)
    if error:
        return {"success": False, "message": error}

    account = get_account_by_pos_code(db, pos_code)
    if not account:
        return {"success": False, "message": f"Account {pos_code} not found"}

    if account.status == "locked":
        return {"success": False, "message": f"Account {pos_code} is already locked"}

    account.status = "locked"
    db.commit()
    log_operation(db, account.id, "lock", "success", performed_by=performed_by)
    return {"success": True, "message": f"Account {pos_code} locked"}


def get_accounts_with_details(db: Session) -> list[dict]:
    # List all accounts enriched with per-account operation counts,
    # last activity, and a human-readable owner derived from the email
    from sqlalchemy import func
    accounts = db.query(SNOCAccount).all()
    result = []
    for acc in accounts:
        complaint_count = db.query(func.count(SNOCOperation.id)).filter(
            SNOCOperation.account_id == acc.id
        ).scalar() or 0

        last_op = db.query(SNOCOperation.created_at).filter(
            SNOCOperation.account_id == acc.id
        ).order_by(SNOCOperation.created_at.desc()).first()

        owner = ""
        if acc.email:
            # "jane.doe@example.com" -> "Jane Doe"
            owner = acc.email.split("@")[0].replace(".", " ").title()

        from datetime import datetime, timezone
        result.append({
            "id": acc.id,
            "pos_code": acc.pos_code,
            "pos_name": acc.pos_name,
            "region": acc.region,
            "phone": acc.phone,
            "email": acc.email,
            "password_hash": acc.password_hash,
            "status": acc.status,
            "created_at": acc.created_at or datetime.now(timezone.utc),
            "updated_at": acc.updated_at or datetime.now(timezone.utc),
            "complaint_count": complaint_count,
            "last_active": last_op[0] if last_op else None,
            "owner": owner,
        })
    return result


def get_account_stats(db: Session) -> dict:
    total = db.query(SNOCAccount).count()
    unlocked = db.query(SNOCAccount).filter(SNOCAccount.status == "active").count()
    locked = db.query(SNOCAccount).filter(SNOCAccount.status == "locked").count()
    return {"total": total, "unlocked": unlocked, "locked": locked}


def get_recent_operations(db: Session, limit: int = 10) -> list[SNOCOperation]:
    # Newest operations first, capped by limit
    return (
        db.query(SNOCOperation)
        .order_by(SNOCOperation.created_at.desc())
        .limit(limit)
        .all()
    )


def get_escalations(db: Session, status: list[str] | None = None) -> list[dict]:
    # Escalation alerts with optional status filter; joins the account to
    # expose pos_code on each escalation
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


def assign_escalation(db: Session, escalation_id: str, performed_by: str) -> dict:
    # Mark the escalation as assigned to a human operator (in_review)
    op = db.query(SNOCOperation).filter(SNOCOperation.id == escalation_id).first()
    if not op:
        return {"success": False, "message": "Escalation not found"}
    op.performed_by = performed_by
    op.status = "in_review"
    db.commit()
    return {"success": True, "message": "Escalation assigned"}


def resolve_escalation(db: Session, escalation_id: str) -> dict:
    # Mark the escalation as resolved
    op = db.query(SNOCOperation).filter(SNOCOperation.id == escalation_id).first()
    if not op:
        return {"success": False, "message": "Escalation not found"}
    op.status = "resolved"
    db.commit()
    return {"success": True, "message": "Escalation resolved"}


def get_operations_by_type(db: Session) -> list[dict]:
    # Count operations grouped by operation_type
    from sqlalchemy import func
    rows = (
        db.query(SNOCOperation.operation_type, func.count(SNOCOperation.id))
        .group_by(SNOCOperation.operation_type)
        .all()
    )
    return [{"name": r[0], "count": r[1]} for r in rows]


def get_operations_for_account(db: Session, pos_code: str) -> list[SNOCOperation]:
    # Full operation history for a single account (empty if pos_code unknown)
    account = get_account_by_pos_code(db, pos_code)
    if not account:
        return []
    return (
        db.query(SNOCOperation)
        .filter(SNOCOperation.account_id == account.id)
        .order_by(SNOCOperation.created_at.desc())
        .all()
    )


def get_kpis(db: Session) -> dict:
    # Dashboard KPIs: counts for today/yesterday/last 30 days, success rates,
    # and pending escalations (based on operation statuses)
    from datetime import datetime, timezone, timedelta
    from sqlalchemy import func

    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow = today + timedelta(days=1)
    yesterday_start = today - timedelta(days=1)
    last_month_start = today - timedelta(days=30)
    last_month_end = today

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

    # Pending escalations = escalation operations still in "escalated" state
    escalations = db.query(SNOCOperation).filter(
        SNOCOperation.operation_type == "escalation",
        SNOCOperation.status == "escalated",
    ).count()

    succeeded = ops_today - failed_today
    succeeded_yesterday = ops_yesterday - failed_yesterday
    succeeded_last_month = ops_last_month - failed_last_month

    operations_today = succeeded
    operations_yesterday = succeeded_yesterday
    operations_last_month = succeeded_last_month

    # Success rate = non-failed ops / total ops; defaults differ per period
    success_rate = ((ops_today - failed_today) / ops_today * 100) if ops_today > 0 else 100.0
    success_rate_yesterday = ((ops_yesterday - failed_yesterday) / ops_yesterday * 100) if ops_yesterday > 0 else 0.0
    success_rate_last_month = ((ops_last_month - failed_last_month) / ops_last_month * 100) if ops_last_month > 0 else 0.0

    return {
        "emails_today": ops_today,
        "ai_success_rate": round(success_rate, 1),
        "operations_today": operations_today,
        "pending_escalations": escalations,
        "emails_yesterday": ops_yesterday,
        "emails_last_month": ops_last_month,
        "operations_yesterday": operations_yesterday,
        "operations_last_month": operations_last_month,
        "success_rate_yesterday": round(success_rate_yesterday, 1),
        "success_rate_last_month": round(success_rate_last_month, 1),
    }


def create_escalation_alert(db: Session, email_id: str, reason: str, pos_code: Optional[str] = None) -> dict:
    # Workflow fallback: persist an escalation operation; link to the account
    # when the pos_code matches an existing one
    account_id = None
    if pos_code:
        account = get_account_by_pos_code(db, pos_code)
        if account:
            account_id = account.id

    log = SNOCOperation(
        account_id=account_id,
        operation_type="escalation",
        status="escalated",
        details={"email_id": email_id, "reason": reason, "pos_code": pos_code},
        performed_by="workflow",
    )
    db.add(log)
    db.commit()
    return {"success": True, "message": f"Escalade créée : {reason}"}
