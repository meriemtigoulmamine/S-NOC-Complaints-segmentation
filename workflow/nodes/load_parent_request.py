from __future__ import annotations

import time
from typing import Any

from workflow.db.queries import fetch_email
from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState

logger = get_logger(__name__)

# Extraction fields that should be inherited from the parent email.
# Only fields that are currently None/empty in the current state will be
# populated — per the rule: never overwrite previously validated values.
_INHERITED_FIELDS = [
    "request_type",
    "pos_code",
    "pos_name",
    "otp_number",
    "error_message",
    "region",
]


def load_parent_request(state: WorkflowState) -> dict:
    """Restore previously extracted data from the parent request.

    Loads the parent email from the database and copies its extracted
    fields into the current workflow state.  Only fields that are still
    ``None`` or empty in the current state are populated — previously
    validated values are never overwritten.

    Returns:
        A dict of fields to merge into the LangGraph state.
    """
    start = time.time()
    email_id = state.get("email_id", "unknown")
    reply_to = state.get("reply_to")
    workflow_id = state.get("workflow_id", "unknown")

    if not reply_to:
        log_event(
            logger,
            {
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "load_parent_request",
                "action": "Load parent request data",
                "status": "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": "No reply_to field — cannot load parent",
                "details": {},
            },
        )
        return {}

    parent = fetch_email(reply_to)
    if parent is None:
        log_event(
            logger,
            {
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "load_parent_request",
                "action": "Load parent request data",
                "status": "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": f"Parent email {reply_to} not found",
                "details": {"reply_to": reply_to},
            },
        )
        return {}

    # Collect inherited field names (for the log) and the updates to merge
    # into the current LangGraph state.
    inherited: list[str] = []
    updates: dict[str, Any] = {}

    for field in _INHERITED_FIELDS:
        current_val = state.get(field)
        parent_val = parent.get(field)

        # Only inherit if current is empty/None and parent has a value.
        if (current_val is None or current_val == "") and parent_val is not None:
            updates[field] = parent_val
            inherited.append(field)

    # Also load the parent's reply count so check_reply_limit can track the thread.
    parent_reply_count = parent.get("replies_count")
    updates["replies_count"] = parent_reply_count if parent_reply_count is not None else 0

    log_event(
        logger,
        {
            "workflow_id": workflow_id,
            "email_id": email_id,
            "node": "load_parent_request",
            "action": "Load parent request data",
            "status": "success",
            "duration_ms": int((time.time() - start) * 1000),
            "message": f"Inherited {len(inherited)} field(s) from parent {reply_to}",
            "details": {
                "reply_to": reply_to,
                "inherited_fields": inherited,
                "skipped_fields": [
                    f for f in _INHERITED_FIELDS if f not in inherited
                ],
            },
        },
    )

    # Return only the fields to merge; LangGraph applies them to the state.
    return updates
