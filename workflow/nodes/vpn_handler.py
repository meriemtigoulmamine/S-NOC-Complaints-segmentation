"""
SNOC Workflow — VPN Handler node.

Executes VPN creation through the SNOC Service API
(``snoc_client.create_vpn``) and reports the outcome back to the state.

Architecture reference:
    "VPN Handler — Executes VPN-related operations through the SNOC Service APIs."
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


def vpn_handler(state: WorkflowState) -> dict:
    # Measure node execution time so logs can report duration_ms.
    start = time.time()
    email_id = state.get("email_id", "unknown")
    pos_code = state.get("pos_code")
    pos_name = state.get("pos_name")
    region = state.get("region", "")
    workflow_id = state.get("workflow_id", "unknown")

    try:
        # Call the SNOC REST client; it never raises (returns a result dict).
        result = snoc_client.create_vpn(
            pos_code=pos_code or "",
            pos_name=pos_name or "",
            region=region,
            phone=state.get("otp_number"),
            email=state.get("requester_email"),
        )
        success = result.get("success", False)

        log_event(
            logger,
            {
                **_LOG_SCHEMA_KEYS,
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "vpn_handler",
                "action": "Create VPN access",
                "status": "success" if success else "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": result.get("message", ""),
                "details": {
                    "pos_code": pos_code,
                    "pos_name": pos_name,
                    "region": region,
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
                "node": "vpn_handler",
                "action": "Create VPN access",
                "status": "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": f"VPN handler failed: {exc}",
                "details": {
                    "pos_code": pos_code,
                    "pos_name": pos_name,
                    "region": region,
                },
            },
        )
        return {"status": "failed", "error_message": str(exc)}
