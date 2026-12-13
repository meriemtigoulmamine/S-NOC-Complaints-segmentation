"""
SNOC Workflow — Database connection manager.

Provides a lazy singleton PostgreSQL connection via ``psycopg2``.
Uses ``DATABASE_URL`` from ``workflow.config.settings`` and runs in
autocommit mode so every write is immediately visible to other processes.
"""

from __future__ import annotations

import logging
from typing import Optional

import psycopg2
from psycopg2.extensions import connection as PgConnection

from workflow.config.settings import DATABASE_URL

logger = logging.getLogger(__name__)

# ── Module-level singleton ────────────────────────────────────────────────

_connection: Optional[PgConnection] = None


def get_connection() -> PgConnection:
    """Return the shared PostgreSQL connection, creating it if necessary.

    The connection is created lazily on first call and reused thereafter.
    It is configured with ``autocommit = True`` so that every write is
    committed immediately without explicit transaction management.

    Returns:
        A :class:`psycopg2.extensions.connection` instance.

    Raises:
        RuntimeError: If ``DATABASE_URL`` is not configured.
    """
    global _connection

    if _connection is not None and not _connection.closed:
        return _connection

    if not DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL is not configured. "
            "Call workflow.config.settings.validate() at startup."
        )

    _connection = psycopg2.connect(DATABASE_URL)
    # Autocommit: every write is committed immediately, no explicit transactions.
    _connection.autocommit = True
    logger.info("PostgreSQL connection established (autocommit mode).")
    return _connection


def close_connection() -> None:
    """Close the shared PostgreSQL connection if it is currently open."""
    global _connection

    if _connection is not None and not _connection.closed:
        _connection.close()
        logger.info("PostgreSQL connection closed.")
    _connection = None
