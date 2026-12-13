"""
OTP endpoint: update the OTP phone number for an existing POS account.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from schemas import OTPRequest, OperationResponse
from services.snoc_service import update_otp
from routers.auth import get_current_user_email

router = APIRouter(prefix="/api/accounts/otp", tags=["otp"])


@router.post("/", response_model=OperationResponse)
def update_otp_endpoint(data: OTPRequest, performed_by: str = Depends(get_current_user_email), db: Session = Depends(get_db)):
    # performed_by defaults to "system" when no valid token is present
    result = update_otp(db, data.pos_code, data.otp_number, performed_by=performed_by)
    return OperationResponse(**result)
