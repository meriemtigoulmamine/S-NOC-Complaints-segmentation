"""
Shared fixtures for the SNOC FastAPI backend test suite.

Provides an in-memory SQLite database and a TestClient for each test.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, JSON
from sqlalchemy.orm import sessionmaker

# Add the backend directory to sys.path so imports work
_backend_dir = str(Path(__file__).resolve().parents[2] / "snoc_platform" / "backend")
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

# Override DATABASE_URL before importing anything from the backend
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

# Patch JSONB -> JSON before importing models (SQLite doesn't support JSONB)
import sqlalchemy.dialects.postgresql as pg_dialect
_orig_jsonb = pg_dialect.JSONB


class _JSONBFallback(JSON):
    """JSONB fallback that renders as JSON on SQLite."""
    pass


# Swap the dialect's JSONB for the JSON fallback while backend modules import
pg_dialect.JSONB = _JSONBFallback

from database import Base, get_db
from main import app

# Restore original after import
pg_dialect.JSONB = _orig_jsonb


# ============================================================================
# Database fixtures — in-memory SQLite (check_same_thread=False for TestClient)
# ============================================================================


@pytest.fixture(scope="session")
def engine():
    """Create an in-memory SQLite engine for the test session."""
    import sqlalchemy.dialects.postgresql as pg
    pg.JSONB = _JSONBFallback
    eng = create_engine(
        "sqlite:///:memory:",
        echo=False,
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=eng)
    pg.JSONB = _orig_jsonb
    return eng


@pytest.fixture()
def db_session(engine):
    """Yield a transactional session; rolls back after each test."""
    connection = engine.connect()
    transaction = connection.begin()
    session = sessionmaker(bind=connection)()

    yield session

    session.close()
    try:
        transaction.rollback()
    except Exception:
        pass
    connection.close()


@pytest.fixture()
def client(db_session):
    """Yield a FastAPI TestClient with the DB dependency overridden."""

    # Point FastAPI's get_db dependency at the transactional test session
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()
