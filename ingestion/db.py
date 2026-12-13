"""
SNOC Ingestion — Database operations.

Manages the PostgreSQL connection and inserts a single email row
into the ``emails`` table (new single-row-per-email schema).
"""

import logging
from typing import Any, Dict

import psycopg2
from psycopg2 import DatabaseError, OperationalError

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# SQL statements (constants)
# ---------------------------------------------------------------------------

# Inserted rows: email_id, requester_email, subject, body, raw_email,
# timestamp, status, reply_to.  Status is hardcoded to 'received' so the
# workflow worker can claim the email on its next poll cycle.
_INSERT_SQL = """
    INSERT INTO emails
        (email_id, requester_email, subject, body, raw_email, timestamp, status, reply_to)
    VALUES
        (%s, %s, %s, %s, %s, %s, 'received', %s)
"""

# Lightweight query used by keepalive() and health().
_HEALTH_SQL = "SELECT 1"


# ---------------------------------------------------------------------------
# EmailDB
# ---------------------------------------------------------------------------

class EmailDB:
    """Thin wrapper around a PostgreSQL connection for the SNOC ingestion
    pipeline.

    Accepts either a ``database_url`` (e.g. Supabase/Neon connection string)
    OR individual ``host``/``port``/``dbname``/``user``/``password`` params.
    If ``database_url`` is provided, individual params are ignored.

    Usage (as a context manager)::

        with EmailDB(database_url="postgresql://user:pass@host:5432/db") as db:
            db.insert_email(data)

    Or manage the connection lifecycle manually::

        db = EmailDB(host="localhost", port=5432, dbname="snoc", user="snoc", password="snoc")
        try:
            db.insert_email(data)
        finally:
            db.close()
    """

    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        dbname: str | None = None,
        user: str | None = None,
        password: str | None = None,
        database_url: str | None = None,
    ) -> None:
        self._host = host
        self._port = port
        self._dbname = dbname
        self._user = user
        self._password = password
        self._database_url = database_url
        self.conn = None
        self._connect()

    def _connect(self) -> None:
        """Open (or re-open) the PostgreSQL connection using stored params."""
        if self._database_url:
            self.conn = psycopg2.connect(self._database_url)
            logger.info("PostgreSQL connection established via DATABASE_URL.")
        else:
            self.conn = psycopg2.connect(
                host=self._host,
                port=self._port,
                dbname=self._dbname,
                user=self._user,
                password=self._password,
            )
            logger.info(
                "PostgreSQL connection established: %s:%d/%s",
                self._host, self._port, self._dbname,
            )
        # Autocommit: every statement commits immediately — no explicit commit() calls.
        self.conn.autocommit = True

    def reconnect(self) -> None:
        """Close any existing connection and open a fresh one."""
        self.close()
        self._connect()
        logger.info("Database reconnected.")

    def close(self) -> None:
        """Close the underlying database connection."""
        if self.conn is not None and not self.conn.closed:
            try:
                self.conn.close()
            except Exception:
                logger.exception("Error closing DB connection (ignored).")
            finally:
                self.conn = None  # type: ignore[assignment]
            logger.info("PostgreSQL connection closed.")

    def __enter__(self) -> "EmailDB":
        return self

    def __exit__(self, *exc_args) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def _ensure_alive(self) -> None:
        """Test the connection with a lightweight query and reconnect if
        the server has dropped it (e.g. SSL EOF, idle timeout, etc.).

        This avoids relying on ``conn.closed``, which can return ``False``
        even after the server closes the TCP connection.
        """
        if self.conn is None:
            self.reconnect()
            return
        try:
            with self.conn.cursor() as cur:
                cur.execute(_HEALTH_SQL)
                cur.fetchone()
        except Exception:
            logger.warning("Connection is dead — reconnecting.")
            self.reconnect()

    def keepalive(self) -> None:
        """Lightweight heartbeat to keep the database connection alive.
        Intended to be called periodically from the listener loop."""
        self._ensure_alive()

    def insert_email(self, email_data: Dict[str, Any]) -> None:
        """Insert a single email row into the database.

        Parameters
        ----------
        email_data : dict
            Must contain keys ``email_id``, ``requester_email``, ``subject``,
            ``body``, ``raw_email``, ``timestamp``.

        Raises
        ------
        psycopg2.Error
            If the INSERT fails after one reconnect attempt.
        """
        self._ensure_alive()

        # Build the parameter tuple in the same order as the _INSERT_SQL placeholders.
        row = (
            email_data["email_id"],
            email_data["requester_email"],
            email_data["subject"],
            email_data["body"],
            email_data["raw_email"],
            email_data["timestamp"],
            email_data.get("reply_to"),
        )

        try:
            with self.conn.cursor() as cur:
                cur.execute(_INSERT_SQL, row)
        except OperationalError:
            logger.warning("Query failed — attempting reconnect and retry.")
            self.reconnect()
            with self.conn.cursor() as cur:
                cur.execute(_INSERT_SQL, row)

        logger.info(
            "Inserted email_id=%s from=%s",
            email_data["email_id"],
            email_data["requester_email"],
        )

    def health(self) -> bool:
        """Return ``True`` if the database connection is alive.

        Attempts a lightweight query; if the connection is dead it will
        automatically reconnect first.
        """
        try:
            self._ensure_alive()
            with self.conn.cursor() as cur:
                cur.execute(_HEALTH_SQL)
                cur.fetchone()
            return True
        except Exception:
            return False
