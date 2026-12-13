from __future__ import annotations

import time
from typing import Literal

from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState

logger = get_logger(__name__)

_LOG_SCHEMA_KEYS = {
    "timestamp": "",
    "workflow_id": "",
}


def check_reply(state: WorkflowState) -> dict:
    """Determine whether the current email is a new request or a reply.

    Inspects the ``reply_to`` field in the workflow state.  If it is
    populated, the email is a reply to a previous conversation; otherwise
    it is treated as a new request.

    Returns:
        A dict with ``reply_to`` (unchanged) and a ``reply_action`` key
        that the graph's conditional edge uses for routing.
    """
    start = time.time()
    email_id = state.get("email_id", "unknown")
    reply_to = state.get("reply_to")
    workflow_id = state.get("workflow_id", "unknown")

    # Only a non-blank reply_to marks the email as a reply.
    is_reply = bool(reply_to and reply_to.strip())

    if is_reply:
        message = f"Email {email_id} identified as reply to {reply_to}"
        outcome = "reply"
    else:
        message = f"Email {email_id} identified as new request"
        outcome = "new_request"

    log_event(
        logger,
        {
            **_LOG_SCHEMA_KEYS,
            "workflow_id": workflow_id,
            "email_id": email_id,
            "node": "check_reply",
            "action": "Determine if email is new request or reply",
            "status": "success",
            "duration_ms": int((time.time() - start) * 1000),
            "message": message,
            "details": {
                "reply_to": reply_to,
                "outcome": outcome,
            },
        },
    )

    return {"reply_to": reply_to}


def route_after_check_reply(state: WorkflowState) -> Literal["new_request", "reply"]:
    """Conditional edge router after ``check_reply``.

    Returns ``"new_request"`` or ``"reply"`` to direct the graph to the
    appropriate next node.
    """
    # Re-derive the classification from state so the edge matches the node.
    reply_to = state.get("reply_to")
    if reply_to and reply_to.strip():
        return "reply"
    return "new_request"
