from __future__ import annotations

import time
from typing import Literal

from workflow.db.queries import update_reply, update_reply_count
from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState

logger = get_logger(__name__)

# A thread may carry at most 2 replies; the 3rd reply triggers escalation.
_REPLY_LIMIT = 3

_LOG_SCHEMA_KEYS = {
    "timestamp": "",
    "workflow_id": "",
}


def check_reply_limit(state: WorkflowState) -> dict:
    """Check whether the reply count is below the allowed threshold.

    Increments the reply counter and persists it to the database.
    If replies have reached the limit (``>= 3``), the workflow should
    escalate the request to a human operator.

    Returns:
        A dict with the updated ``replies_count``.
    """
    start = time.time()
    email_id = state.get("email_id", "unknown")
    reply_to = state.get("reply_to")
    workflow_id = state.get("workflow_id", "unknown")

    # Read the parent's reply count (loaded into state by load_parent_request)
    # and increment it — this tracks total replies in the thread.
    parent_count = int(state.get("replies_count", 0))
    new_count = parent_count + 1
    within_limit = new_count < _REPLY_LIMIT

    # Increment the parent's reply count in the DB (thread-level tracking).
    if reply_to:
        update_reply_count(email_id=reply_to, replies_count=new_count)

    # Persist the incremented count + status on the current (child) email too.
    update_reply(
        email_id=email_id,
        reply_to=reply_to or "",
        replies_count=new_count,
        status="processing" if within_limit else "escalated",
    )

    log_event(
        logger,
        {
            **_LOG_SCHEMA_KEYS,
            "workflow_id": workflow_id,
            "email_id": email_id,
            "node": "check_reply_limit",
            "action": "Verify reply count limit",
            "status": "success",
            "duration_ms": int((time.time() - start) * 1000),
            "message": (
                f"Reply {new_count}/{_REPLY_LIMIT - 1} — "
                f"{'within limit' if within_limit else 'limit exceeded, escalating'}"
            ),
            "details": {
                "replies_count": new_count,
                "reply_limit": _REPLY_LIMIT - 1,
                "within_limit": within_limit,
            },
        },
    )

    return {"replies_count": new_count}


def route_after_reply_limit(
    state: WorkflowState,
) -> Literal["ok", "exceeded"]:
    """Conditional edge router after ``check_reply_limit``.

    Returns ``"ok"`` if replies are within the limit, ``"exceeded"`` if
    the limit has been reached or exceeded.
    """
    # Mirrors the node's arithmetic: count == REPLY_LIMIT means already escalated.
    count = int(state.get("replies_count", 0))
    if count >= _REPLY_LIMIT:
        return "exceeded"
    return "ok"
