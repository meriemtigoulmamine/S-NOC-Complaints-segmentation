"""
Settings endpoints: in-memory profile, email config, preferences, and API key
management. Values live only in process memory (reset on restart).
"""

from __future__ import annotations

import secrets
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api/settings", tags=["settings"])

# In-memory mock profile of the logged-in user
PROFILE = {
    "username": "Rezzoug Amira",
    "email": "amira@snoc.dz",
    "role": "Admin",
}

# In-memory email/Gmail configuration (password masked in responses)
EMAIL_CONFIG = {
    "gmail_email": "snoc.inbox@gmail.com",
    "gmail_app_password": "********",
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 587,
    "mail_from": "noreply@snoc.dz",
    "poll_interval": 120,
}

# In-memory workflow/UI preferences
PREFERENCES = {
    "log_level": "INFO",
    "max_replies_per_thread": 5,
    "llm_provider": "gemini",
    "theme": "light",
}

# In-memory security settings (API key shown partially masked)
SECURITY = {
    "api_key": "snoc-mock-key-123",
    "two_factor_enabled": False,
    "session_timeout_minutes": 60,
}

class ProfileUpdate(BaseModel):
    username: Optional[str] = None
    email: Optional[str] = None

class PasswordChange(BaseModel):
    current_password: str
    new_password: str
    confirm_password: str

class EmailConfigUpdate(BaseModel):
    gmail_email: Optional[str] = None
    gmail_app_password: Optional[str] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    mail_from: Optional[str] = None
    poll_interval: Optional[int] = None

class PreferencesUpdate(BaseModel):
    log_level: Optional[str] = None
    max_replies_per_thread: Optional[int] = None
    llm_provider: Optional[str] = None
    theme: Optional[str] = None


@router.get("/profile")
def get_profile():
    return PROFILE


@router.put("/profile")
def update_profile(data: ProfileUpdate):
    # Mutate the in-memory profile; None fields are ignored
    if data.username is not None:
        PROFILE["username"] = data.username
    if data.email is not None:
        PROFILE["email"] = data.email
    return {"success": True, "profile": PROFILE}


@router.put("/password")
def change_password(data: PasswordChange):
    # Basic validation only; nothing is actually persisted
    if data.new_password != data.confirm_password:
        raise HTTPException(status_code=400, detail="New passwords do not match")
    if len(data.new_password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")
    return {"success": True, "message": "Password changed successfully"}


@router.get("/email-config")
def get_email_config():
    # Never reveal the stored app password; always mask it
    safe = {**EMAIL_CONFIG}
    if safe["gmail_app_password"] != "********":
        safe["gmail_app_password"] = "********"
    return safe


@router.put("/email-config")
def update_email_config(data: EmailConfigUpdate):
    # Apply each provided field to the in-memory config
    if data.gmail_email is not None:
        EMAIL_CONFIG["gmail_email"] = data.gmail_email
    if data.gmail_app_password is not None:
        EMAIL_CONFIG["gmail_app_password"] = data.gmail_app_password
    if data.smtp_host is not None:
        EMAIL_CONFIG["smtp_host"] = data.smtp_host
    if data.smtp_port is not None:
        EMAIL_CONFIG["smtp_port"] = data.smtp_port
    if data.mail_from is not None:
        EMAIL_CONFIG["mail_from"] = data.mail_from
    if data.poll_interval is not None:
        EMAIL_CONFIG["poll_interval"] = data.poll_interval
    safe = {**EMAIL_CONFIG}
    if safe["gmail_app_password"] != "********":
        safe["gmail_app_password"] = "********"
    return {"success": True, "email_config": safe}


@router.get("/preferences")
def get_preferences():
    return PREFERENCES


@router.put("/preferences")
def update_preferences(data: PreferencesUpdate):
    if data.log_level is not None:
        PREFERENCES["log_level"] = data.log_level
    if data.max_replies_per_thread is not None:
        PREFERENCES["max_replies_per_thread"] = data.max_replies_per_thread
    if data.llm_provider is not None:
        PREFERENCES["llm_provider"] = data.llm_provider
    if data.theme is not None:
        PREFERENCES["theme"] = data.theme
    return {"success": True, "preferences": PREFERENCES}


@router.get("/security")
def get_security():
    # Expose the API key truncated to the first 8 characters
    return {**SECURITY, "api_key": f"{SECURITY['api_key'][:8]}..."}


@router.post("/security/regenerate-key")
def regenerate_api_key():
    # Generate a fresh random API key (in-memory only)
    new_key = f"snoc-{secrets.token_hex(16)}"
    SECURITY["api_key"] = new_key
    return {"success": True, "api_key": new_key}