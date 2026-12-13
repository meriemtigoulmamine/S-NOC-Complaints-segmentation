"""
SNOC LangGraph Workflow — Node: Persist Validation Results.

Stores all extracted fields and validation feedback in the Workflow Database.
This is the terminal write before routing to handler nodes or escalation.

Always persists:
- Feedback via ``update_feedback``
- All 5 extracted fields via ``update_extraction``
  (``otp_number`` is set to ``None`` on validation failure)

On validation failure, status is ``awaiting_reply`` so the workflow waits
for the requester to reply with corrected information.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from workflow.db.queries import update_extraction, update_feedback
from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState

logger = get_logger(__name__)


def persist_validation_results(state: WorkflowState) -> dict[str, Any]:
    """Persist validation results to the database.

    Persists all 5 extracted fields plus feedback regardless of pass/fail.
    Status determines the next routing step:
    1. Validation passed → status = ``processing``, continue to handlers
    2. Validation failed → status = ``awaiting_reply``, send feedback email

    Args:
        state: Current workflow state.

    Returns:
        The same state with status updated to reflect the persistence result.
    """
    email_id = state.get("email_id", "")
    workflow_id = state.get("workflow_id", "")
    feedback = state.get("feedback") or ""
    validation_passed = state.get("validation_passed", False)

    # Determine status based on validation result
    if validation_passed:
        status = "processing"
    else:
        status = "awaiting_reply"

    # Persist to the Workflow Database — the DB is the source of truth
    # (architecture.md) and must reflect the validation outcome.
    try:
        # Always persist feedback and extracted fields. On validation
        # failure, persist everything except the invalid OTP so that
        # reply emails can inherit valid fields (request_type, pos_code,
        # pos_name) from the parent rather than re-extracting them.
        update_feedback(email_id=email_id, feedback=feedback, status=status)
        update_extraction(
            email_id=email_id,
            request_type=state.get("request_type"),
            pos_code=state.get("pos_code"),
            pos_name=state.get("pos_name"),
            otp_number=state.get("otp_number") if validation_passed else None,
            error_message=state.get("error_message"),
            status=status,
        )

        log_event(logger, {
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "workflow_id": workflow_id,
            "email_id": email_id,
            "node": "persist_validation_results",
            "action": "Persist validation results",
            "status": "success",
            "duration_ms": 0,
            "message": f"Persisted validation results. Status: {status}",
            "details": {
                "status": status,
                "feedback_length": len(feedback),
                "validation_passed": validation_passed,
            },
        })

    except Exception as exc:
        # ── DB write failed → escalate ─────────────────────────────────
        state["status"] = "failed"

        log_event(logger, {
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "workflow_id": workflow_id,
            "email_id": email_id,
            "node": "persist_validation_results",
            "action": "Persist validation results",
            "status": "failure",
            "duration_ms": 0,
            "message": f"Failed to persist: {exc}",
            "details": {"error": str(exc)},
        })
        # Return the full state (not a partial dict) so the router sees
        # status='failed' and takes the 'escalate' edge.
        return state

    # Update status on the state to reflect persistence result
    state["status"] = status
    return state


def route_after_persist_validation(
    state: WorkflowState,
) -> Literal["vpn", "otp", "password_reset", "account_unlock", "feedback", "escalate"]:
    """Conditional edge router after ``persist_validation_results``.

    Routes based on persistence outcome and validation result:
    - ``"escalate"`` — DB write failed (status == "failed")
    - ``"feedback"`` — validation failed, send feedback to requester
    - ``"vpn"`` / ``"otp"`` / ``"password_reset"`` / ``"account_unlock"`` —
      validation passed, route to the appropriate handler by request type.
    """
    if state.get("status") == "failed":
        return "escalate"
    if not state.get("validation_passed"):
        return "feedback"
    rt = state.get("request_type", "")
    if rt == "VPN":
        return "vpn"
    if rt == "OTP Update":
        return "otp"
    if rt == "Password Reset":
        return "password_reset"
    if rt == "Unlock Account":
        return "account_unlock"
    # Defensive fallback: a validated request type that is not one of the
    # four known types escalates instead of routing to an unknown handler.
    return "escalate"
