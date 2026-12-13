"""
Account management endpoints: list/create accounts, stats, lock/unlock,
and fetch a single account by POS code.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import SNOCAccount
from schemas import AccountCreate, AccountResponse, AccountStatsResponse, OperationResponse
from services.snoc_service import create_account, get_account_by_pos_code, get_account_stats, get_accounts_with_details, lock_account, unlock_account
from routers.auth import get_current_user_email

router = APIRouter(prefix="/api/accounts", tags=["accounts"])


@router.get("/")
def list_accounts(db: Session = Depends(get_db)):
    # Returns accounts enriched with complaint_count / last_active / owner;
    # re-raises with a traceback for easier debugging
    try:
        result = get_accounts_with_details(db)
        print(f"DEBUG: Got {len(result)} accounts")
        return result
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise


@router.post("/", response_model=AccountResponse, status_code=201)
def create_new_account(data: AccountCreate, db: Session = Depends(get_db)):
    # Reject duplicates on the application level before inserting
    existing = get_account_by_pos_code(db, data.pos_code)
    if existing:
        raise HTTPException(status_code=400, detail=f"Account {data.pos_code} already exists")
    account = create_account(db, data.pos_code, data.pos_name, data.region, data.phone, data.email, data.password)
    return account


@router.get("/stats", response_model=AccountStatsResponse)
def account_stats(db: Session = Depends(get_db)):
    # Total / unlocked / locked counts used by the dashboard
    return get_account_stats(db)


@router.post("/{pos_code}/lock", response_model=OperationResponse)
def lock_account_endpoint(pos_code: str, performed_by: str = Depends(get_current_user_email), db: Session = Depends(get_db)):
    result = lock_account(db, pos_code, performed_by=performed_by)
    return OperationResponse(**result)


@router.post("/{pos_code}/unlock", response_model=OperationResponse)
def unlock_account_endpoint(pos_code: str, performed_by: str = Depends(get_current_user_email), db: Session = Depends(get_db)):
    # Empty region: the router-level unlock has no region context (service fills it)
    result = unlock_account(db, pos_code, "", performed_by=performed_by)
    return OperationResponse(**result)


@router.get("/{pos_code}", response_model=AccountResponse)
def get_account(pos_code: str, db: Session = Depends(get_db)):
    account = get_account_by_pos_code(db, pos_code)
    if not account:
        raise HTTPException(status_code=404, detail=f"Account {pos_code} not found")
    return account
