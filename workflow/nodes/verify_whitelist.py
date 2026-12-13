from __future__ import annotations

import time
from typing import Literal

from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState
from workflow.tools.ad_service import check_whitelist

logger = get_logger(__name__)

_ACTION = "Verify sender is whitelisted in Active Directory"
_LOG_SCHEMA_KEYS = {
    "timestamp": "",
    "workflow_id": "",
}


def verify_whitelist(state: WorkflowState) -> dict:
    """Use the Active Directory Service to verify whether the sender is
    authorised and retrieve metadata such as the sender's region.

    Returns:
        A dict with ``whitelisted`` and ``region`` keys.
    """
    start = time.time()
    email_id = state.get("email_id", "unknown")
    requester_email = state.get("requester_email", "")
    workflow_id = state.get("workflow_id", "unknown")

    # Query the CSV-backed Active Directory mock for this sender's
    # authorization status and region.
    result = check_whitelist(requester_email)
    # Missing keys in the service response default to not-whitelisted / no region.
    whitelisted = result.get("whitelisted", False)
    region = result.get("region")

    # Status is always "success" — the node executed successfully.
    # The whitelisted flag reflects the business result, not execution status.
    log_event(
        logger,
        {
            **_LOG_SCHEMA_KEYS,
            "workflow_id": workflow_id,
            "email_id": email_id,
            "node": "verify_whitelist",
            "action": _ACTION,
            "status": "success",
            "duration_ms": int((time.time() - start) * 1000),
            "message": (
                f"Sender {requester_email} is "
                f"{'whitelisted' if whitelisted else 'NOT whitelisted'}"
                f"{f' (region: {region})' if region else ''}"
            ),
            "details": {
                "requester_email": requester_email,
                "whitelisted": whitelisted,
                "region": region,
            },
        },
    )

    return {"whitelisted": whitelisted, "region": region}


def route_after_whitelist(state: WorkflowState) -> Literal["authorized", "not_authorized"]:
    """Conditional edge router after ``verify_whitelist``.

    Returns ``"authorized"`` if the sender is whitelisted, otherwise
    ``"not_authorized"``.
    """
    # The whitelisted flag written by verify_whitelist decides the branch.
    if state.get("whitelisted", False):
        return "authorized"
    return "not_authorized"
