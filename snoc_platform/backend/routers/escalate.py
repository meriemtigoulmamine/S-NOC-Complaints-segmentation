"""
Escalation endpoints: create escalation alerts, list them (optionally filtered
by status), and assign/resolve individual escalations.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from database import get_db
from schemas import EscalationRequest, OperationResponse
from services.snoc_service import create_escalation_alert, get_escalations, assign_escalation, resolve_escalation
from routers.auth import get_current_user_email

router = APIRouter(prefix="/api/accounts/escalate", tags=["escalate"])


@router.post("/", response_model=OperationResponse)
def escalate_endpoint(data: EscalationRequest, db: Session = Depends(get_db)):
    # Workflow fallback: record an alert for a request automation cannot handle
    result = create_escalation_alert(db, data.email_id, data.reason, data.pos_code)
    return OperationResponse(**result)


@router.get("/")
def list_escalations(status: Optional[list[str]] = Query(None), db: Session = Depends(get_db)):
    # status is an optional multi-value query param, e.g. ?status=escalated&status=in_review
    return get_escalations(db, status)


@router.post("/{escalation_id}/assign")
def assign_endpoint(escalation_id: str, performed_by: str = Depends(get_current_user_email), db: Session = Depends(get_db)):
    result = assign_escalation(db, escalation_id, performed_by)
    return result


@router.post("/{escalation_id}/resolve")
def resolve_endpoint(escalation_id: str, db: Session = Depends(get_db)):
    result = resolve_escalation(db, escalation_id)
    return result
