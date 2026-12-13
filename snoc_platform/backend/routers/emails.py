"""
Email endpoints: list ingested emails (mirror of the workflow emails table).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from models import SNOCEmail
from pydantic import BaseModel, ConfigDict
from typing import Optional, Any
from datetime import datetime


class EmailResponse(BaseModel):
    # from_attributes: serialize SNOCEmail ORM rows directly
    model_config = ConfigDict(from_attributes=True, coerce_numbers_to_str=True)

    email_id: str
    requester_email: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None
    status: Optional[str] = None
    timestamp: Optional[datetime] = None
    request_type: Optional[str] = None
    region: Optional[str] = None
    pos_code: Optional[str] = None
    pos_name: Optional[str] = None
    otp_number: Optional[str] = None
    whitelisted: Optional[Any] = None
    replies_count: Optional[int] = None
    reply_to: Optional[str] = None
    feedback: Optional[str] = None
    error_message: Optional[str] = None


router = APIRouter(prefix="/api/emails", tags=["emails"])


@router.get("/", response_model=list[EmailResponse])
def list_emails(db: Session = Depends(get_db)):
    # All emails, newest first
    return (
        db.query(SNOCEmail)
        .order_by(SNOCEmail.timestamp.desc())
        .all()
    )
