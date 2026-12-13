"""
SNOC Workflow — Send Feedback Email node.

Uses the Gmail Service to send a response to the requester asking for
missing or invalid information.

Architecture reference:
    "Send Feedback Email — Uses the Gmail Service to send a response
    requesting any missing or invalid information from the requester."
"""

from __future__ import annotations

import time

from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState
from workflow.tools.gmail_service import send_email

logger = get_logger(__name__)

# Template keys shared by every log event; actual values are filled in per event.
_LOG_SCHEMA_KEYS = {
    "timestamp": "",
    "workflow_id": "",
}


def send_feedback_email(state: WorkflowState) -> dict:
    """Reply to the processed email with validation feedback.

    The reply is threaded via ``In-Reply-To`` / ``References`` using
    ``state["email_id"]`` (which stores the original email's ``Message-ID``
    header).  The subject is prefixed with ``Re:`` so it appears as a
    threaded reply in the requester's inbox.

    Args:
        state: Current workflow state.

    Returns:
        ``{"status": "processing"}`` on success, or
        ``{"status": "failed"}`` on any failure.
    """
    # Measure node execution time so logs can report duration_ms.
    start = time.time()
    # Read the values needed by this node, defaulting missing keys safely.
    email_id = state.get("email_id", "unknown")
    workflow_id = state.get("workflow_id", "unknown")
    requester_email = state.get("requester_email", "")
    feedback = state.get("feedback", "")
    subject = state.get("subject", "")

    # ── Early return: no recipient ──────────────────────────────────────
    if not requester_email:
        log_event(
            logger,
            {
                **_LOG_SCHEMA_KEYS,
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "send_feedback_email",
                "action": "Send feedback email to requester",
                "status": "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": "Cannot send feedback: no recipient email address",
                "details": {
                    "recipient": "",
                },
            },
        )
        return {"status": "failed"}

    # ── Send the reply ─────────────────────────────────────────────────
    # email_id stores the original Message-ID header; pass it as
    # In-Reply-To/References so the feedback stays in the same thread.
    msg_id = email_id if email_id != "unknown" else ""
    # "Re:" prefix makes the reply appear as a threaded reply in the inbox.
    reply_subject = f"Re: {subject}" if subject else "Re: your SNOC request"
    result = send_email(
        to=requester_email,
        subject=reply_subject,
        body=feedback,
        in_reply_to=msg_id or None,
        references=msg_id or None,
    )

    if result.get("success"):
        log_event(
            logger,
            {
                **_LOG_SCHEMA_KEYS,
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "send_feedback_email",
                "action": "Send feedback email to requester",
                "status": "success",
                "duration_ms": int((time.time() - start) * 1000),
                "message": f"Feedback sent to {requester_email}",
                "details": {
                    "recipient": requester_email,
                },
            },
        )
        # Success: the workflow now waits for the requester's corrected reply.
        return {"status": "awaiting_reply"}

    log_event(
        logger,
        {
            **_LOG_SCHEMA_KEYS,
            "workflow_id": workflow_id,
            "email_id": email_id,
            "node": "send_feedback_email",
            "action": "Send feedback email to requester",
            "status": "failure",
            "duration_ms": int((time.time() - start) * 1000),
            "message": f"Failed to send feedback: {result.get('message', 'unknown error')}",
            "details": {
                "recipient": requester_email,
            },
        },
    )
    return {"status": "failed"}
