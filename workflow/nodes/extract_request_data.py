"""
SNOC LangGraph Workflow — Node: Extract Request Data.

Uses the Information Extraction LLM to populate only the missing fields
in the workflow state from the current email. Existing fields must never
be overwritten.

Returns only the extracted fields as a partial state update (LangGraph
pattern). Returns empty dict when nothing needs extraction.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from workflow.db.queries import fetch_email
from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState
from workflow.tools.extraction_llm import extract_fields

logger = get_logger(__name__)

# All fields that the extraction tool can fill.
# Extraction is triggered whenever ANY of these is missing.
_EXTRACTABLE_FIELDS = ["request_type", "pos_code", "pos_name", "otp_number", "error_message"]


def extract_request_data(state: WorkflowState) -> dict[str, Any]:
    """Extract missing fields from the email using the LLM.

    Reads the current state, identifies which required fields are still
    None/empty, calls the extraction tool, and returns only the newly
    extracted fields. Never overwrites existing fields.

    On failure, sets status to 'failed'.

    Args:
        state: Current workflow state (read-only copy from LangGraph).

    Returns:
        Partial state dict with only extracted fields, or empty dict.
    """
    email_id = state.get("email_id", "")
    workflow_id = state.get("workflow_id", "")

    # ── 1. Build existing state for the tool ───────────────────────────
    existing_state = {f: state.get(f) for f in _EXTRACTABLE_FIELDS}

    # ── 2. Check what's missing (any extractable field) ─────────────────
    missing = [f for f in _EXTRACTABLE_FIELDS if not existing_state.get(f)]

    # None or empty-string values count as missing; everything else is kept.
    # When nothing is missing, return {} so LangGraph applies no state update.
    if not missing:
        logger.info(
            "All fields already extracted for email=%s. Nothing to do.",
            email_id,
        )
        return {}

    # ── 3. Build parent context for replies ─────────────────────────────
    reply_to = state.get("reply_to")
    parent_context = None
    if reply_to:
        # Reply handling: load the parent email from the DB so the LLM
        # gets the original conversation as context for missing fields.
        parent = fetch_email(reply_to)
        if parent:
            parent_context = {
                "subject": parent.get("subject", ""),
                "body": parent.get("body", ""),
            }
            logger.info(
                "Loaded parent context for reply email=%s: subject=%s",
                email_id, parent_context["subject"],
            )

    # ── 4. Call the extraction tool ─────────────────────────────────────
    # Hand current known values (existing_state) to the extraction tool
    # so the LLM is asked to fill only the remaining gaps.
    try:
        extracted = extract_fields(
            subject=state.get("subject", ""),
            body=state.get("body", ""),
            existing_state=existing_state,
            workflow_id=workflow_id,
            email_id=email_id,
            parent_context=parent_context,
        )
    except Exception as exc:
        # ── Failure → mark as failed ───────────────────────────────────
        log_event(logger, {
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "workflow_id": workflow_id,
            "email_id": email_id,
            "node": "extract_request_data",
            "action": "Extract request information",
            "status": "failure",
            "duration_ms": 0,
            "message": f"Extraction failed: {exc}",
            "details": {"error": str(exc)},
        })
        # status='failed' is the failure signal consumed by route_after_extract.
        return {"status": "failed"}

    # ── 4. Filter to only valid extracted fields ───────────────────────
    result: dict[str, Any] = {}
    # Keep only known extractable fields with non-None values; anything
    # else returned by the LLM is discarded from the partial update.
    for field, value in extracted.items():
        if field in _EXTRACTABLE_FIELDS and value is not None:
            result[field] = value

    # ── 5. Log success ─────────────────────────────────────────────────
    log_event(logger, {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "workflow_id": workflow_id,
        "email_id": email_id,
        "node": "extract_request_data",
        "action": "Extract request information",
        "status": "success",
        "duration_ms": 0,
        "message": f"Extracted {len(result)} field(s) from email",
        "details": {
            "fields_requested": missing,
            "fields_extracted": list(result.keys()),
        },
    })

    return result


def route_after_extract(state: WorkflowState) -> Literal["success", "failure"]:
    """Conditional edge router after ``extract_request_data``.

    Returns ``"failure"`` if extraction set status to ``"failed"``,
    otherwise ``"success"``.
    """
    # The extraction node sets status='failed' on exception; any other
    # outcome (including no extraction needed) counts as success.
    if state.get("status") == "failed":
        return "failure"
    return "success"
