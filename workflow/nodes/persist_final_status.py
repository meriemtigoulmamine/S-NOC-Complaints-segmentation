"""
SNOC Workflow — Persist Final Status node.

This is the **terminal** LangGraph node.  It writes the final workflow
status to the Workflow Database and returns an empty dict (no state
mutations).

Architecture reference:
    "Persist Final Status — Writes the final workflow status (such as
    completed, failed, escalated, or waiting_for_user) to the Workflow
    Database before the workflow terminates."
"""

from __future__ import annotations

import time

from workflow.db.queries import update_completion
from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState

logger = get_logger(__name__)

# Baseline keys merged into every log event: guarantees the `timestamp`
# key is present (workflow_id below overrides the empty default).
_LOG_SCHEMA_KEYS = {
    "timestamp": "",
    "workflow_id": "",
}


def persist_final_status(state: WorkflowState) -> dict:
    """Persist the final workflow status to the database.

    This is a terminal node — it returns ``{}`` to indicate no further
    state mutations are needed.

    Args:
        state: The current workflow state (must contain ``email_id`` and
               ``status``).

    Returns:
        An empty dict (``{}``).
    """
    # Record the start time to compute duration_ms for the log event.
    start = time.time()
    email_id = state.get("email_id", "unknown")
    workflow_id = state.get("workflow_id", "unknown")
    status = state.get("status", "unknown")

    # Terminal DB write: persist the final status. Unlike other nodes,
    # there is no try/except here — failures propagate to the runtime.
    update_completion(email_id=email_id, status=status)

    log_event(
        logger,
        {
            **_LOG_SCHEMA_KEYS,
            "workflow_id": workflow_id,
            "email_id": email_id,
            "node": "persist_final_status",
            "action": "Persist final workflow status",
            "status": "success",
            "duration_ms": int((time.time() - start) * 1000),
            "message": f"Final status for {email_id}: {status}",
            "details": {
                "status": status,
            },
        },
    )

    return {}
