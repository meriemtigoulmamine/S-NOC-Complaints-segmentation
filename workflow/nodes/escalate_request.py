"""
SNOC Workflow — Escalate Request node.

Creates an escalation in the SNOC Service whenever the workflow cannot
continue automatically (e.g. sender not whitelisted, missing data, etc.).

Architecture reference:
    "Escalate Request — Creates an escalation in the SNOC Service whenever
    the workflow cannot continue automatically."
"""

from __future__ import annotations

import time

from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState
from workflow.tools.snoc_service import snoc_client

logger = get_logger(__name__)

# Template keys shared by every log event; actual values are filled in per event.
_LOG_SCHEMA_KEYS = {
    "timestamp": "",
    "workflow_id": "",
}


def escalate_request(state: WorkflowState) -> dict:
    # Measure node execution time so logs can report duration_ms.
    start = time.time()
    email_id = state.get("email_id", "unknown")
    workflow_id = state.get("workflow_id", "unknown")
    # Derive a human-readable escalation reason from the state.
    reason = _determine_reason(state)

    # Context fields attached to the escalation (and to its log entries).
    details: dict = {
        "request_type": state.get("request_type"),
        "pos_code": state.get("pos_code"),
        "requester_email": state.get("requester_email", ""),
    }
    # Validation feedback is only attached when present.
    feedback = state.get("feedback")
    if feedback:
        details["feedback"] = feedback

    try:
        # Create the escalation ticket in SNOC; never raises (returns a dict).
        result = snoc_client.create_escalation(
            email_id=email_id,
            reason=reason,
            pos_code=state.get("pos_code"),
        )
        snoc_success = result.get("success", False)

        log_event(
            logger,
            {
                **_LOG_SCHEMA_KEYS,
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "escalate_request",
                "action": "Escalate request to human operator",
                "status": "success" if snoc_success else "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": f"Escalation created: {reason}",
                "details": {
                    "reason": reason,
                    **details,
                },
            },
        )
    except Exception as exc:
        log_event(
            logger,
            {
                **_LOG_SCHEMA_KEYS,
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "escalate_request",
                "action": "Escalate request to human operator",
                "status": "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": f"Escalation failed: {exc}",
                "details": {
                    "reason": reason,
                    **details,
                },
            },
        )

    # The workflow always ends in "escalated" even if the SNOC call failed:
    # the request must not silently continue without human review.
    return {"status": "escalated", "error_message": reason}


def _determine_reason(state: WorkflowState) -> str:
    # Only the whitelist flag is checked here; all other failure paths
    # (extraction errors, reply limits, etc.) fall back to the generic reason.
    if not state.get("whitelisted", False):
        return "Sender not whitelisted"
    return "Workflow cannot continue automatically"
