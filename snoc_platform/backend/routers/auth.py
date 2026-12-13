"""
Authentication: JWT creation/verification, login/me endpoints, and seeding
of the default dashboard users (bcrypt-hashed passwords).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from config import JWT_ALGORITHM, JWT_EXPIRY_HOURS, JWT_SECRET
from database import get_db
from models import User

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    token: str
    email: str
    name: str
    role: str


class MeResponse(BaseModel):
    email: str
    name: str
    role: str


def create_token(email: str) -> str:
    # JWT payload: subject = user email, issued-at and expiry timestamps
    payload = {
        "sub": email,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def verify_token(token: str) -> str | None:
    # Returns the subject email if the signature/expiry are valid, else None
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload.get("sub")
    except jwt.PyJWTError:
        return None


def get_current_user_email(request: Request) -> str:
    # Best-effort actor name for operation logs; falls back to "system"
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return "system"
    email = verify_token(auth.removeprefix("Bearer "))
    return email or "system"


def get_current_user(token: str, db: Session) -> User | None:
    email = verify_token(token)
    if not email:
        return None
    return db.query(User).filter(User.email == email).first()


@router.post("/login", response_model=LoginResponse)
def login(req: LoginRequest, db: Session = Depends(get_db)):
    # Email is lowercased before lookup; bcrypt.checkpw compares the submitted
    # password against the stored hash (constant-time comparison)
    user = db.query(User).filter(User.email == req.email.lower()).first()
    if not user or not bcrypt.checkpw(req.password.encode(), user.password_hash.encode()):
        raise HTTPException(status_code=401, detail="Email ou mot de passe incorrect")

    token = create_token(user.email)
    return LoginResponse(token=token, email=user.email, name=user.name, role=user.role)


@router.get("/me", response_model=MeResponse)
def me(request: Request, db: Session = Depends(get_db)):
    # Return the currently authenticated user's profile
    authorization = request.headers.get("Authorization")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token manquant")
    user = get_current_user(authorization.removeprefix("Bearer "), db)
    if not user:
        raise HTTPException(status_code=401, detail="Token invalide")
    return MeResponse(email=user.email, name=user.name, role=user.role)


def seed_users(db: Session):
    # Only seed on an empty users table (idempotent at startup)
    existing = db.query(User).count()
    if existing > 0:
        return

    default_users = [
        {"email": "admin@snoc.dz", "password": "admin123", "name": "Admin SNOC", "role": "admin"},
        {"email": "animateur@snoc.dz", "password": "anim123", "name": "Animateur", "role": "animateur"},
    ]
    for u in default_users:
        # bcrypt with a random salt; store the hash, never the plaintext
        pw_hash = bcrypt.hashpw(u["password"].encode(), bcrypt.gensalt()).decode()
        db.add(User(email=u["email"], password_hash=pw_hash, name=u["name"], role=u["role"]))
    db.commit()
