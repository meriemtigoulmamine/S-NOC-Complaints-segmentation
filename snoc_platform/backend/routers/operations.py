"""
Operations endpoints: recent operations, counts by type, a log feed with
actor classification, and per-account operation history.
"""

from __future__ import annotations
from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload
from pydantic import BaseModel

from database import get_db
from schemas import OperationLogResponse, OperationTypeCount
from services.snoc_service import get_recent_operations, get_operations_by_type, get_operations_for_account
from models import SNOCOperation


class SnocLogEntry(BaseModel):
    # Flattened log entry for the audit-log page
    model_config = {"from_attributes": True}

    id: str
    timestamp: datetime
    actor: Optional[str] = None
    actor_type: str = "system"
    action: str
    target: Optional[str] = None
    result: str


router = APIRouter(prefix="/api/operations", tags=["operations"])


@router.get("/recent", response_model=list[OperationLogResponse])
def recent_operations(db: Session = Depends(get_db)):
    return get_recent_operations(db)


@router.get("/by-type", response_model=list[OperationTypeCount])
def operations_by_type(db: Session = Depends(get_db)):
    return get_operations_by_type(db)


@router.get("/logs", response_model=list[SnocLogEntry])
def snoc_logs(db: Session = Depends(get_db)):
    # Audit feed: last 500 operations joined with their account (for pos_code)
    ops = (
        db.query(SNOCOperation)
        .options(joinedload(SNOCOperation.account))
        .order_by(SNOCOperation.created_at.desc())
        .limit(500)
        .all()
    )
    result = []
    for op in ops:
        # Classify the actor: AI (system/ai), workflow, or human
        actor = op.performed_by or "System"
        if actor.lower() == "system" or actor.lower() == "ai":
            actor_type = "ai"
        elif actor.lower() == "workflow":
            actor_type = "system"
        else:
            actor_type = "human"

        action = op.operation_type.replace("_", " ").title()
        target = op.account.pos_code if op.account else None

        # Map raw statuses to display labels
        status = op.status or "pending"
        if status == "success":
            result_label = "Success"
        elif status in ("failed", "error"):
            result_label = "Failed"
        elif status in ("escalated", "pending"):
            result_label = "Pending"
        else:
            result_label = status.capitalize()

        result.append(SnocLogEntry(
            id=str(op.id),
            timestamp=op.created_at,
            actor=actor,
            actor_type=actor_type,
            action=action,
            target=target,
            result=result_label,
        ))
    return result


@router.get("/{pos_code}", response_model=list[OperationLogResponse])
def operations_for_account(pos_code: str, db: Session = Depends(get_db)):
    return get_operations_for_account(db, pos_code)
