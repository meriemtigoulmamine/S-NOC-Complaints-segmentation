"""
FastAPI entry point for the mock SNOC business platform.

Builds the application: creates the DB tables, registers CORS + JWT auth
middleware and all 14 routers, seeds default users at startup, and launches
the proactive chat analysis background task.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


from database import engine, Base, SessionLocal
from middleware import AuthMiddleware
from routers import accounts, vpn, unlock, otp, password, escalate, operations, dashboard, emails, analytics, logs, auth, settings, chat

# Create all tables from models.py on startup (idempotent CREATE IF NOT EXISTS)
Base.metadata.create_all(bind=engine)

app = FastAPI(title="SNOC Platform API", version="1.0.0")

# CORS: permissive for local development; exposes X-Total-Count used by the logs endpoints
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    expose_headers=["X-Total-Count"],
    allow_headers=["*"],
)
# Global guard: rejects requests without a valid Bearer token except for the exempt paths
app.add_middleware(AuthMiddleware)

app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(vpn.router)
app.include_router(unlock.router)
app.include_router(otp.router)
app.include_router(password.router)
app.include_router(escalate.router)
app.include_router(operations.router)
app.include_router(dashboard.router)
app.include_router(emails.router)
app.include_router(analytics.router)
app.include_router(logs.router)
app.include_router(settings.router)
app.include_router(chat.router)


@app.get("/")
def root():
    # Root info endpoint pointing to the interactive OpenAPI docs
    return {"message": "SNOC Platform API", "docs": "/docs"}


@app.get("/health")
def health():
    # Simple liveness probe (exempt from auth via the middleware)
    return {"status": "ok"}


@app.on_event("startup")
def on_startup():
    # Seed the default users (admin@snoc.dz / animateur@snoc.dz) on first run
    db = SessionLocal()
    try:
        auth.seed_users(db)
    finally:
        db.close()

    # Schedule the periodic chat analysis loop as a background asyncio task
    import asyncio
    from workflow.chat.proactive_engine import periodic_analysis
    asyncio.create_task(periodic_analysis())
