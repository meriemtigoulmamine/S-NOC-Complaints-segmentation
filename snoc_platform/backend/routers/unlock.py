"""
Account unlock endpoint: set a locked account back to active.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from schemas import UnlockRequest, OperationResponse
from services.snoc_service import unlock_account
from routers.auth import get_current_user_email

router = APIRouter(prefix="/api/accounts/unlock", tags=["unlock"])


@router.post("/", response_model=OperationResponse)
def unlock_account_endpoint(data: UnlockRequest, performed_by: str = Depends(get_current_user_email), db: Session = Depends(get_db)):
    result = unlock_account(db, data.pos_code, data.region, performed_by=performed_by)
    return OperationResponse(**result)
