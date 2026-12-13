"""
SNOC Workflow — OTP Handler node.

Executes OTP updates through the SNOC Service API
(``snoc_client.update_otp``) and reports the outcome back to the state.

Architecture reference:
    "OTP Handler — Executes OTP-related operations through the SNOC Service APIs."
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


def otp_handler(state: WorkflowState) -> dict:
    # Measure node execution time so logs can report duration_ms.
    start = time.time()
    email_id = state.get("email_id", "unknown")
    pos_code = state.get("pos_code")
    otp_number = state.get("otp_number")
    workflow_id = state.get("workflow_id", "unknown")

    try:
        # Call the SNOC REST client; it never raises (returns a result dict).
        result = snoc_client.update_otp(
            pos_code=pos_code or "",
            otp_number=otp_number or "",
        )
        success = result.get("success", False)

        log_event(
            logger,
            {
                **_LOG_SCHEMA_KEYS,
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "otp_handler",
                "action": "Update OTP number",
                "status": "success" if success else "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": result.get("message", ""),
                "details": {
                    "pos_code": pos_code,
                    "otp_number": otp_number,
                },
            },
        )

        # Propagate the API outcome back into the workflow state.
        return {
            "status": "completed" if success else "failed",
            "error_message": result.get("message", ""),
        }

    # Defensive catch: an unexpected client exception becomes a failed outcome.
    except Exception as exc:
        log_event(
            logger,
            {
                **_LOG_SCHEMA_KEYS,
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "otp_handler",
                "action": "Update OTP number",
                "status": "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": f"OTP handler failed: {exc}",
                "details": {
                    "pos_code": pos_code,
                    "otp_number": otp_number,
                },
            },
        )
        return {"status": "failed", "error_message": str(exc)}
