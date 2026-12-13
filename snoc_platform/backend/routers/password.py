"""
Password reset endpoint: generate a new default password for a POS account.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from schemas import PasswordResetRequest, OperationResponse
from services.snoc_service import reset_password
from routers.auth import get_current_user_email

router = APIRouter(prefix="/api/accounts/password", tags=["password"])


@router.post("/", response_model=OperationResponse)
def reset_password_endpoint(data: PasswordResetRequest, performed_by: str = Depends(get_current_user_email), db: Session = Depends(get_db)):
    result = reset_password(db, data.pos_code, data.email, performed_by=performed_by)
    return OperationResponse(**result)
