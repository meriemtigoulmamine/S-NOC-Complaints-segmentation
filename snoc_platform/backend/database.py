"""
SQLAlchemy engine, session factory, and declarative base for the SNOC backend.

Defaults to a local SQLite file (snoc_local.db) when DATABASE_URL is unset;
uses PostgreSQL connection settings when a non-SQLite URL is configured.
"""

from __future__ import annotations

import os
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base

from config import DATABASE_URL

# Fall back to a local SQLite file when no DATABASE_URL is provided
DB_URL = DATABASE_URL or "sqlite:///./snoc_local.db"
# SQLite requires check_same_thread=False when accessed from multiple threads (FastAPI workers)
connect_args = {"check_same_thread": False} if DB_URL.startswith("sqlite") else {}

engine_kwargs = dict(
    connect_args=connect_args,
    pool_pre_ping=True,
    pool_recycle=300,
)

# For PostgreSQL, prefer SSL if the server supports it
if not DB_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"sslmode": "prefer"}

engine = create_engine(DB_URL, **engine_kwargs)
# Session factory bound to the engine; each request gets its own session
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


def get_db():
    # FastAPI dependency: yields a session and always closes it when the request ends
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
