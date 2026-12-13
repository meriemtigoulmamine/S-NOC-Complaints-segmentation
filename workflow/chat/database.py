"""
SQLAlchemy setup for the chat subsystem: DATABASE_URL with a SQLite fallback
(snoc_local.db) so the chat can run without PostgreSQL during development.
"""

from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base

from workflow.config.settings import DATABASE_URL

# Fall back to a local SQLite file when DATABASE_URL is not set.
DB_URL = DATABASE_URL or "sqlite:///./snoc_local.db"
# SQLite needs check_same_thread=False to serve FastAPI's thread pool.
connect_args = {"check_same_thread": False} if DB_URL.startswith("sqlite") else {}

# Keep the pool healthy: verify connections on checkout and recycle them every 5 minutes.
engine_kwargs = dict(
    connect_args=connect_args,
    pool_pre_ping=True,
    pool_recycle=300,
)

# PostgreSQL connections prefer SSL but fall back to plaintext when unavailable.
if not DB_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"sslmode": "prefer"}

engine = create_engine(DB_URL, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


def get_db():
    # FastAPI dependency: yields one session per request and always closes it.
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
