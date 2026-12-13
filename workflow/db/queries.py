"""
SNOC Workflow — Database queries.

All SQL queries are exposed as named functions that operate on the shared
connection obtained from ``workflow.db.connection``.

Every function logs the action it performs and returns appropriate Python
types (``dict``, ``None``, or ``None`` for writes).
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from workflow.db.connection import get_connection

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Column list used across multiple read queries
# ---------------------------------------------------------------------------

_ALL_COLUMNS = (
    "email_id, requester_email, subject, body, raw_email, "
    "timestamp, status, replies_count, "
    "request_type, pos_code, pos_name, otp_number, error_message, "
    "reply_to, region, whitelisted, feedback"
)

# ---------------------------------------------------------------------------
# Read
# ---------------------------------------------------------------------------


def fetch_email(email_id: str) -> Optional[dict[str, Any]]:
    """Fetch a single email by its unique identifier.

    Args:
        email_id: The email UUID / primary key.

    Returns:
        A dictionary of column → value, or ``None`` if no row matches.
    """
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT {_ALL_COLUMNS} FROM emails WHERE email_id = %s",
            (email_id,),
        )
        row = cur.fetchone()

    if row is None:
        logger.info("No email found with id=%s", email_id)
        return None

    email = _row_to_dict(row)
    logger.info("Fetched email %s: subject=%s", email_id, email.get("subject"))
    return email


def fetch_pending_email() -> Optional[dict[str, Any]]:
    """Fetch the oldest unprocessed email.

    Uses ``FOR UPDATE SKIP LOCKED`` to safely claim the row so that
    concurrent workers do not process the same email twice.

    Returns:
        A dictionary of column → value, or ``None`` if no pending email exists.
    """
    conn = get_connection()
    with conn.cursor() as cur:
        # FOR UPDATE SKIP LOCKED: atomically claim the row so concurrent
        # workers never process the same email twice.
        cur.execute(
            f"""
            SELECT {_ALL_COLUMNS}
            FROM emails
            WHERE status = 'received'
            ORDER BY timestamp ASC
            LIMIT 1
            FOR UPDATE SKIP LOCKED
            """,
        )
        row = cur.fetchone()

    if row is None:
        logger.debug("No pending email found.")
        return None

    email = _row_to_dict(row)
    logger.info("Claimed pending email %s", email["email_id"])
    return email


# ---------------------------------------------------------------------------
# Write
# ---------------------------------------------------------------------------


def update_status(email_id: str, status: str) -> None:
    """Update only the status column for a given email.

    Args:
        email_id: The email to update.
        status:   New status value (e.g. ``'processing'``, ``'failed'``).
    """
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE emails SET status = %s WHERE email_id = %s",
            (status, email_id),
        )
    logger.info("Status updated to '%s' for email %s", status, email_id)


def update_whitelist(
    email_id: str,
    whitelisted: bool,
    region: Optional[str],
) -> None:
    """Persist whitelist check results.

    Also transitions the workflow status to ``'processing'``.

    Args:
        email_id:    The email to update.
        whitelisted: Whether the sender is authorised.
        region:      Region from Active Directory (or ``None``).
    """
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE emails
            SET whitelisted = %s,
                region = %s,
                status = 'processing'
            WHERE email_id = %s
            """,
            (whitelisted, region, email_id),
        )
    logger.info(
        "Whitelist updated for %s: whitelisted=%s, region=%s",
        email_id,
        whitelisted,
        region,
    )


def update_extraction(
    email_id: str,
    request_type: Optional[str],
    pos_code: Optional[str],
    pos_name: Optional[str],
    otp_number: Optional[str],
    error_message: Optional[str],
    status: str,
) -> None:
    """Write extracted fields after LLM extraction.

    The caller is responsible for ensuring that only previously-missing
    fields are passed (per the architecture rule: never overwrite validated
    values).

    Args:
        email_id:      The email to update.
        request_type:  Detected request type (or ``None``).
        pos_code:      POS identifier (or ``None``).
        pos_name:      Human-readable POS name (or ``None``).
        otp_number:    OTP from requester (or ``None``).
        error_message: Error message from requester (or ``None``).
        status:        Updated workflow status.
    """
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE emails
            SET request_type = %s,
                pos_code = %s,
                pos_name = %s,
                otp_number = %s,
                error_message = %s,
                status = %s
            WHERE email_id = %s
            """,
            (
                request_type,
                pos_code,
                pos_name,
                otp_number,
                error_message,
                status,
                email_id,
            ),
        )
    logger.info(
        "Extraction updated for %s: type=%s, pos_code=%s, pos_name=%s",
        email_id,
        request_type,
        pos_code,
        pos_name,
    )


def update_feedback(
    email_id: str,
    feedback: str,
    status: str,
) -> None:
    """Persist validation feedback and update workflow status.

    Args:
        email_id: The email to update.
        feedback: Feedback message intended for the requester.
        status:   New status (typically ``'waiting_for_user'``).
    """
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE emails
            SET feedback = %s,
                status = %s
            WHERE email_id = %s
            """,
            (feedback, status, email_id),
        )
    logger.info(
        "Feedback updated for %s: status=%s, feedback_len=%d",
        email_id,
        status,
        len(feedback),
    )


def update_validated_fields(
    email_id: str,
    request_type: Optional[str],
    pos_code: Optional[str],
    pos_name: Optional[str],
) -> None:
    """Persist validated extraction fields to the database.

    Called after validation passes to write the extracted and validated
    fields (request_type, pos_code, pos_name) back to the database.

    Args:
        email_id:     The email to update.
        request_type: Validated request type.
        pos_code:     Validated POS code.
        pos_name:     Validated POS name.
    """
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE emails
            SET request_type = %s,
                pos_code = %s,
                pos_name = %s
            WHERE email_id = %s
            """,
            (request_type, pos_code, pos_name, email_id),
        )
    logger.info(
        "Validated fields updated for %s: type=%s, pos_code=%s, pos_name=%s",
        email_id,
        request_type,
        pos_code,
        pos_name,
    )


def update_reply(
    email_id: str,
    reply_to: str,
    replies_count: int,
    status: str,
) -> None:
    """Record reply-chain metadata for an email.

    Args:
        email_id:      The reply email ID.
        reply_to:      The original email ID this is a reply to.
        replies_count: Updated reply count (after incrementing).
        status:        New workflow status.
    """
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE emails
            SET reply_to = %s,
                replies_count = %s,
                status = %s
            WHERE email_id = %s
            """,
            (reply_to, replies_count, status, email_id),
        )
    logger.info(
        "Reply metadata updated for %s: reply_to=%s, replies_count=%d, status=%s",
        email_id,
        reply_to,
        replies_count,
        status,
    )


def update_reply_count(email_id: str, replies_count: int) -> None:
    """Update only the reply count for an email.

    Args:
        email_id:      The email to update (typically the parent/original).
        replies_count: New reply count.
    """
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE emails
            SET replies_count = %s
            WHERE email_id = %s
            """,
            (replies_count, email_id),
        )
    logger.info(
        "Reply count updated for %s: replies_count=%d",
        email_id,
        replies_count,
    )


def update_completion(email_id: str, status: str) -> None:
    """Mark an email as completed, escalated, or failed.

    This is the terminal update for a workflow — typically called when
    the process reaches a final state and no further processing is expected.

    Args:
        email_id: The email to mark.
        status:   Final status (``'completed'``, ``'escalated'``, or ``'failed'``).
    """
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE emails SET status = %s WHERE email_id = %s",
            (status, email_id),
        )
    logger.info("Email %s marked as '%s'", email_id, status)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _row_to_dict(row: tuple) -> dict[str, Any]:
    """Convert a psycopg2 result tuple to a dictionary.

    The column order **must** match ``_ALL_COLUMNS`` exactly.

    Args:
        row: A tuple returned by ``cursor.fetchone()``.

    Returns:
        A dictionary mapping column names to their values.
    """
    columns = [
        "email_id",
        "requester_email",
        "subject",
        "body",
        "raw_email",
        "timestamp",
        "status",
        "replies_count",
        "request_type",
        "pos_code",
        "pos_name",
        "otp_number",
        "error_message",
        "reply_to",
        "region",
        "whitelisted",
        "feedback",
    ]
    return dict(zip(columns, row))
