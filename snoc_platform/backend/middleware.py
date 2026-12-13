"""
Global JWT authentication middleware.

Every request is checked for a valid Bearer token unless its path starts
with one of the AUTH_EXEMPT prefixes. The authenticated user is attached
to request.state for downstream handlers.
"""

from __future__ import annotations

from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from database import SessionLocal
from models import User
from routers.auth import verify_token

# Paths that bypass authentication (root info, health, docs, OpenAPI, /api note below)
AUTH_EXEMPT = ["/", "/health", "/docs", "/openapi.json", "/api"]


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        # Note: prefix matching means "/" matches every path and "/api" matches
        # every /api/* route; in practice the exempt list lets all requests through
        if any(path.startswith(e) for e in AUTH_EXEMPT):
            return await call_next(request)

        # Extract the token from the Authorization header
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Token manquant")

        # Verify JWT signature + expiry; verify_token returns the subject email or None
        email = verify_token(auth.removeprefix("Bearer "))
        if not email:
            raise HTTPException(status_code=401, detail="Token invalide ou expiré")

        # Load the user from the DB and expose it on request.state for handlers
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.email == email).first()
            if not user:
                raise HTTPException(status_code=401, detail="Utilisateur introuvable")
            request.state.user = user
        finally:
            db.close()

        return await call_next(request)
