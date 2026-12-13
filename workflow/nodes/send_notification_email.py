"""
SNOC Workflow — Send Notification Email node.

Notifies every supervisor listed in ``data/supervisors.csv`` by email
whenever a request has been escalated and needs manual intervention.
"""

from __future__ import annotations

import csv
import pathlib
import time

from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState
from workflow.tools.gmail_service import send_email

logger = get_logger(__name__)

# Template keys shared by every log event; actual values are filled in per event.
_LOG_SCHEMA_KEYS = {
    "timestamp": "",
    "workflow_id": "",
}

# Path of the supervisors CSV, resolved relative to this file
# (workflow/nodes/ -> repo root / data / supervisors.csv).
_SUPERVISORS_CSV_PATH = str(
    pathlib.Path(__file__).resolve().parent.parent.parent / "data" / "supervisors.csv"
)


def _load_supervisors() -> list[dict[str, str]]:
    # Read the supervisor CSV as a list of dicts (one dict per row).
    # Returns an empty list when the file is missing so the caller can skip.
    try:
        with open(_SUPERVISORS_CSV_PATH, mode="r", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except (FileNotFoundError, ValueError):
        return []


def _build_notification_body(state: WorkflowState) -> str:
    # Build the French notification text from state fields,
    # falling back to "N/A" when a value is missing.
    request_type = state.get("request_type") or "N/A"
    pos_code = state.get("pos_code") or "N/A"
    requester_email = state.get("requester_email") or "N/A"
    # Use the stored error message as the escalation reason, or a generic one.
    reason = state.get("error_message") or "Workflow cannot continue automatically"

    lines = [
        "[Notification Automatique SNOC]",
        "",
        "Une plainte a ete escaladee et necessite une intervention manuelle.",
        "",
        f"Type de demande : {request_type}",
        f"Code POS : {pos_code}",
        f"Requérant : {requester_email}",
        f"Motif : {reason}",
        "",
        "Veuillez consulter le tableau de bord SNOC pour plus de details.",
        "",
        "Cordialement,",
        "Systeme Automatise SNOC",
    ]
    return "\n".join(lines)


def send_notification_email(state: WorkflowState) -> dict:
    # Measure node execution time so logs can report duration_ms.
    start = time.time()
    email_id = state.get("email_id", "unknown")
    workflow_id = state.get("workflow_id", "unknown")
    subject = state.get("subject", "")

    # No supervisors configured: nothing to notify, treated as completed.
    supervisors = _load_supervisors()
    if not supervisors:
        log_event(
            logger,
            {
                **_LOG_SCHEMA_KEYS,
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "send_notification_email",
                "action": "Notify supervisors",
                "status": "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": "No supervisors found in CSV; skipping notifications",
                "details": {"csv_path": _SUPERVISORS_CSV_PATH},
            },
        )
        return {"status": "completed"}

    body = _build_notification_body(state)
    notification_subject = (
        f"[Escalade] {subject}" if subject else "[SNOC] Plainte escaladee - action requise"
    )

    sent_count = 0
    failed_count = 0
    failed_recipients: list[str] = []

    # Send one notification per supervisor, tracking successes and failures.
    for supervisor in supervisors:
        name = (supervisor.get("name") or "").strip()
        email = (supervisor.get("email") or "").strip()
        # Skip rows without an email address.
        if not email:
            continue

        result = send_email(
            to=email,
            subject=notification_subject,
            body=f"Bonjour {name},\n\n{body}",
        )

        if result.get("success"):
            sent_count += 1
        else:
            failed_count += 1
            failed_recipients.append(email)

    duration = int((time.time() - start) * 1000)
    log_event(
        logger,
        {
            **_LOG_SCHEMA_KEYS,
            "workflow_id": workflow_id,
            "email_id": email_id,
            "node": "send_notification_email",
            "action": "Notify supervisors",
            "status": "success" if failed_count == 0 else "partial",
            "duration_ms": duration,
            "message": f"Supervisor notifications: {sent_count} sent, {failed_count} failed",
            "details": {
                "supervisor_count": len(supervisors),
                "sent": sent_count,
                "failed": failed_count,
                "failed_recipients": failed_recipients,
            },
        },
    )

    # Failed only when every notification failed; a partial success is still
    # reported as completed (some supervisors were notified).
    if failed_count > 0 and sent_count == 0:
        return {"status": "failed"}
    return {"status": "completed"}
