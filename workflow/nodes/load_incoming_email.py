from __future__ import annotations

import time

from workflow.db.queries import fetch_email
from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState

logger = get_logger(__name__)

# Placeholder keys required by the structured logging schema.
# They are re-filled with real values on every log event.
_LOG_SCHEMA_KEYS = {
    "timestamp": "",
    "workflow_id": "",
}


def load_incoming_email(state: WorkflowState) -> dict:
    """Read the newly ingested email from the Workflow Database and
    initialize the LangGraph state with its contents.

    Returns:
        A dict with all fields populated from the database record.
    """
    start = time.time()
    email_id = state.get("email_id", "")
    workflow_id = state.get("workflow_id", "")

    # Without an email_id there is nothing to load — fail fast.
    if not email_id:
        log_event(
            logger,
            {
                **_LOG_SCHEMA_KEYS,
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "load_incoming_email",
                "action": "Load incoming email from database",
                "status": "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": "Empty email_id — cannot load",
                "details": {"email_id": email_id},
            },
        )
        return {"status": "failed"}

    # The database is the source of truth: load the stored row for this email.
    email = fetch_email(email_id)
    if email is None:
        log_event(
            logger,
            {
                **_LOG_SCHEMA_KEYS,
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "load_incoming_email",
                "action": "Load incoming email from database",
                "status": "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": f"Email {email_id} not found in database",
                "details": {"email_id": email_id},
            },
        )
        return {"status": "failed"}

    # Map the database columns onto the LangGraph state fields (working memory).
    updates = {
        "email_id": email.get("email_id", email_id),
        "requester_email": email.get("requester_email", ""),
        "subject": email.get("subject", ""),
        "body": email.get("body", ""),
        "raw_email": email.get("raw_email", ""),
        "timestamp": str(email.get("timestamp", "")),
        "status": email.get("status", "received"),
        # Normalize a NULL replies_count to 0 so the counter is always an int.
        "replies_count": int(email.get("replies_count") or 0),
        "reply_to": email.get("reply_to"),
        "whitelisted": bool(email.get("whitelisted", False)),
        "region": email.get("region"),
        "request_type": email.get("request_type"),
        "pos_code": email.get("pos_code"),
        "pos_name": email.get("pos_name"),
        "otp_number": email.get("otp_number"),
        "error_message": email.get("error_message"),
        "feedback": email.get("feedback"),
    }

    log_event(
        logger,
        {
            **_LOG_SCHEMA_KEYS,
            "workflow_id": workflow_id,
            "email_id": email_id,
            "node": "load_incoming_email",
            "action": "Load incoming email from database",
            "status": "success",
            "duration_ms": int((time.time() - start) * 1000),
            "message": f"Loaded email {email_id}: {email.get('subject', '')}",
            "details": {
                "email_id": email_id,
                "subject": email.get("subject"),
                "requester_email": email.get("requester_email"),
                "status": email.get("status"),
            },
        },
    )

    return updates
