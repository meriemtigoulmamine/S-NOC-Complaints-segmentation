"""
SNOC Ingestion — Polling listener.

Connects to Gmail via IMAP and PostgreSQL, then loops forever polling for
unseen emails and inserting them (one row per team version) into the database.
"""

import logging
import time
from typing import Optional

from ingestion.config import (
    DATABASE_URL,
    DB_HOST,
    DB_NAME,
    DB_PASSWORD,
    DB_PORT,
    DB_USER,
    GMAIL_APP_PASSWORD,
    GMAIL_EMAIL,
    IMAP_PORT,
    IMAP_SERVER,
    POLL_INTERVAL,
)
from ingestion.db import EmailDB
from ingestion.email_reader import EmailReader

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Retry / back-off settings
# ---------------------------------------------------------------------------

_MAX_RETRIES = 3               # consecutive IMAP connection retries
_BASE_BACKOFF_SEC = 2          # initial back-off for IMAP reconnect
_MAX_BACKOFF_SEC = 60          # cap on back-off


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def run_listener() -> None:
    """Entry point for the listener mode.

    - Opens a connection to Gmail IMAP.
    - Opens a connection to PostgreSQL.
    - Runs an infinite loop:
        1. Poll for UNSEEN emails.
        2. For each email, insert a single row into the database.
        3. Sleep ``POLL_INTERVAL`` seconds.
    - Handles :exc:`KeyboardInterrupt` gracefully.
    """
    reader: Optional[EmailReader] = None
    db: Optional[EmailDB] = None
    consecutive_failures = 0
    _cycle_count = 0  # heartbeat counter

    try:
        # --- Database (fail-fast if unavailable) ---
        logger.info("Connecting to PostgreSQL ...")
        if DATABASE_URL:
            db = EmailDB(database_url=DATABASE_URL)
        else:
            db = EmailDB(
                host=DB_HOST,
                port=DB_PORT,
                dbname=DB_NAME,
                user=DB_USER,
                password=DB_PASSWORD,
            )

        # --- IMAP ---
        reader = _connect_reader()

        logger.info(
            "Listener started. Polling every %d s for new emails ...",
            POLL_INTERVAL,
        )

        # Infinite poll cycle — exits only via KeyboardInterrupt or a fatal error.
        while True:
            try:
                emails = reader.poll_unseen()

                if emails:
                    logger.info("Processing %d new email(s).", len(emails))
                    for email_data in emails:
                        try:
                            db.insert_email(email_data)
                        except Exception:
                            logger.exception(
                                "Failed to insert email %s — skipping.",
                                email_data.get("email_id", "unknown"),
                            )
                    consecutive_failures = 0
                else:
                    logger.debug("No new emails. Sleeping %d s ...", POLL_INTERVAL)
                    # Heartbeat every ~15 min so we know the listener is alive
                    if _cycle_count % 10 == 0:
                        logger.info("Listener alive — last poll found 0 emails. Next poll in %d s.", POLL_INTERVAL)
                    _cycle_count += 1

                # Keep IMAP connection alive — NOOP is lightweight and
                # prevents Gmail from closing idle connections.
                if reader is not None and reader.mail is not None:
                    try:
                        reader.mail.noop()
                    except Exception:
                        pass  # Will fail on next poll and trigger reconnect

                # Keep DB connection alive — Supabase pooler drops idle
                # connections (SSL EOF). A lightweight SELECT 1 every poll
                # cycle prevents the timeout.
                if db is not None:
                    try:
                        db.keepalive()
                    except Exception:
                        logger.exception("DB keepalive failed (will retry).")

            except Exception:
                consecutive_failures += 1
                logger.exception(
                    "Poll iteration failed (%d consecutive failure(s)).",
                    consecutive_failures,
                )
                if consecutive_failures >= _MAX_RETRIES:
                    logger.warning("Too many failures. Reconnecting IMAP ...")
                    try:
                        reader = _reconnect_reader(reader)
                        consecutive_failures = 0
                    except Exception as reconnect_err:
                        logger.exception(
                            "IMAP reconnect also failed — continuing loop. "
                            "Error: %s", reconnect_err,
                        )

            # Fixed-interval sleep at the end of every cycle, successful or not.
            time.sleep(POLL_INTERVAL)

    except KeyboardInterrupt:
        logger.info("Received KeyboardInterrupt — shutting down listener.")

    except Exception:
        logger.exception("Fatal error in listener main loop.")
        raise

    finally:
        if reader is not None:
            reader.disconnect()
        if db is not None:
            db.close()
        logger.info("Listener shut down.")


# ---------------------------------------------------------------------------
# IMAP connection helpers
# ---------------------------------------------------------------------------

def _connect_reader() -> EmailReader:
    """Create an :class:`EmailReader`, connect, and return it.

    Retries up to ``_MAX_RETRIES`` times with exponential back-off.
    """
    last_error: Optional[Exception] = None
    for attempt in range(1, _MAX_RETRIES + 1):
        try:
            reader = EmailReader(GMAIL_EMAIL, GMAIL_APP_PASSWORD)
            reader.connect()
            return reader
        except Exception as exc:
            last_error = exc
            # Exponential backoff: 2s, 4s, 8s, ... capped at _MAX_BACKOFF_SEC.
            backoff = min(_BASE_BACKOFF_SEC * (2 ** (attempt - 1)), _MAX_BACKOFF_SEC)
            logger.warning(
                "IMAP connection attempt %d/%d failed: %s. "
                "Retrying in %d s ...",
                attempt,
                _MAX_RETRIES,
                exc,
                backoff,
            )
            time.sleep(backoff)

    raise RuntimeError(
        f"Could not connect to Gmail IMAP after {_MAX_RETRIES} attempts. "
        f"Last error: {last_error}"
    )


def _reconnect_reader(old_reader: Optional[EmailReader]) -> EmailReader:
    """Disconnect the old reader (if any) and create a fresh connection."""
    if old_reader is not None:
        try:
            old_reader.disconnect()
        except Exception:
            logger.exception("Error disconnecting stale reader (ignored).")
    return _connect_reader()
