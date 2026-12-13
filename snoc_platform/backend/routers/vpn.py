"""
VPN endpoint: create a VPN account (creates the SNOC account with a default password).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from schemas import VPNRequest, OperationResponse
from services.snoc_service import execute_vpn
from routers.auth import get_current_user_email

router = APIRouter(prefix="/api/accounts/vpn", tags=["vpn"])


@router.post("/", response_model=OperationResponse)
def create_vpn_account(data: VPNRequest, performed_by: str = Depends(get_current_user_email), db: Session = Depends(get_db)):
    result = execute_vpn(db, data.pos_code, data.pos_name, data.region, data.phone, data.email, performed_by=performed_by)
    return OperationResponse(**result)
