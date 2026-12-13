from __future__ import annotations

import time
from typing import Literal

from workflow.db.queries import update_whitelist
from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState

logger = get_logger(__name__)

_LOG_SCHEMA_KEYS = {
    "timestamp": "",
    "workflow_id": "",
}


def persist_whitelist_status(state: WorkflowState) -> dict:
    """Write the whitelist verification results to the Workflow Database,
    including the ``whitelisted`` and ``region`` fields.

    The region is passed through as-is from state.  Normalization of region
    for non-whitelisted senders is the responsibility of ``verify_whitelist``,
    not this persist node.

    Returns:
        A dict with ``whitelisted`` and ``region`` (unchanged).
    """
    start = time.time()
    email_id = state.get("email_id", "unknown")
    whitelisted = state.get("whitelisted", False)
    region = state.get("region")
    workflow_id = state.get("workflow_id", "unknown")

    # Sync the whitelist verdict back to the database (source of truth).
    update_whitelist(
        email_id=email_id,
        whitelisted=whitelisted,
        region=region,
    )

    log_event(
        logger,
        {
            **_LOG_SCHEMA_KEYS,
            "workflow_id": workflow_id,
            "email_id": email_id,
            "node": "persist_whitelist_status",
            "action": "Persist whitelist status to database",
            "status": "success",
            "duration_ms": int((time.time() - start) * 1000),
            "message": f"Persisted whitelist: whitelisted={whitelisted}, region={region}",
            "details": {
                "whitelisted": whitelisted,
                "region": region,
            },
        },
    )

    return {"whitelisted": whitelisted, "region": region}


def route_after_persist_whitelist(
    state: WorkflowState,
) -> Literal["authorized", "not_authorized"]:
    """Conditional edge router after ``persist_whitelist_status``.

    Returns ``"authorized"`` if the sender is whitelisted, otherwise
    ``"not_authorized"``.
    """
    # Re-read the whitelisted flag from state to decide the graph branch.
    if state.get("whitelisted", False):
        return "authorized"
    return "not_authorized"
