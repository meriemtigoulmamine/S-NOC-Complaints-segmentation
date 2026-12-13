"""
SNOC Workflow — Send Reply Email node.

Sends a one-way notification email to the requester after the workflow
reaches a terminal outcome — whether the action succeeded, failed, or
was escalated to a human operator.

This node is *always* called before ``persist_final_status`` so that
every request that enters the system gets a reply (not only validation
failures).

Architecture reference:
    "Send Reply Email — Notifies the requester of the final outcome of
    their request (success, failure, or escalation)."
"""

from __future__ import annotations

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


def send_reply_email(state: WorkflowState) -> dict:
    """Send a terminal notification email to the requester.

    Builds an appropriate message based on ``state["status"]``:

    * ``completed``  → confirmation that the operation succeeded.
    * ``failed``     → notification that the operation could not be processed.
    * ``escalated``  → notification that the request was forwarded to a human.

    The reply is threaded via ``In-Reply-To`` / ``References`` using
    ``state["email_id"]`` so it appears as a threaded reply in the
    requester's inbox.

    Args:
        state: Current workflow state.

    Returns:
        ``{"status": "completed"}`` on success, or
        ``{"status": "failed"}`` on any failure.
    """
    # Measure node execution time so logs can report duration_ms.
    start = time.time()
    email_id = state.get("email_id", "unknown")
    requester_email = state.get("requester_email", "")
    subject = state.get("subject", "")
    outcome = state.get("status", "unknown")
    workflow_id = state.get("workflow_id", "unknown")

    # ── Early return: no recipient ──────────────────────────────────────
    if not requester_email:
        log_event(
            logger,
            {
                **_LOG_SCHEMA_KEYS,
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "send_reply_email",
                "action": "Send terminal notification to requester",
                "status": "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": "Cannot send reply: no recipient email address",
                "details": {
                    "recipient": "",
                    "outcome": outcome,
                },
            },
        )
        return {"status": "failed"}

    # ── Build the reply body based on outcome ───────────────────────────
    reply_body = _build_reply_body(state)
    reply_subject = f"Re: {subject}" if subject else "Re: your SNOC request"

    # ── Send the email ─────────────────────────────────────────────────
    # email_id stores the original Message-ID header; pass it as
    # In-Reply-To/References so the reply stays in the same thread.
    msg_id = email_id if email_id != "unknown" else ""
    result = send_email(
        to=requester_email,
        subject=reply_subject,
        body=reply_body,
        in_reply_to=msg_id or None,
        references=msg_id or None,
    )

    if result.get("success"):
        log_event(
            logger,
            {
                **_LOG_SCHEMA_KEYS,
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "send_reply_email",
                "action": "Send terminal notification to requester",
                "status": "success",
                "duration_ms": int((time.time() - start) * 1000),
                "message": f"Reply sent to {requester_email} (outcome={outcome})",
                "details": {
                    "recipient": requester_email,
                    "outcome": outcome,
                },
            },
        )
        return {"status": "completed"}

    log_event(
        logger,
        {
            **_LOG_SCHEMA_KEYS,
            "workflow_id": workflow_id,
            "email_id": email_id,
            "node": "send_reply_email",
            "action": "Send terminal notification to requester",
            "status": "failure",
            "duration_ms": int((time.time() - start) * 1000),
            "message": f"Failed to send reply: {result.get('message', 'unknown error')}",
            "details": {
                "recipient": requester_email,
                "outcome": outcome,
            },
        },
    )
    return {"status": "failed"}


def _build_reply_body(state: WorkflowState) -> str:
    """Construct a human-readable reply body based on the workflow outcome.

    Args:
        state: Current workflow state.

    Returns:
        A plain-text message describing the outcome.
    """
    outcome = state.get("status", "unknown")
    request_type = state.get("request_type") or "request"
    pos_code = state.get("pos_code") or ""
    pos_name = state.get("pos_name") or ""
    error_message = state.get("error_message") or ""
    feedback = state.get("feedback") or ""

    # Build POS description for the message
    pos_description = f"POS {pos_code}"
    if pos_name:
        pos_description = f"{pos_name} ({pos_code})"

    lines: list[str] = []

    # Each outcome gets a dedicated French message (completed / failed /
    # escalated), with a generic fallback for any other status value.
    if outcome == "completed":
        lines.append(f"Votre demande de {request_type} pour {pos_description} a été traitée avec succès.")
        if error_message:
            lines.append("")
            lines.append(f"Détails : {error_message}")
        lines.append("")
        lines.append(f"Opération : {request_type}")
        lines.append(f"Code POS : {pos_code}")
        if pos_name:
            lines.append(f"Nom POS : {pos_name}")
        lines.append("Statut : Terminé")
        lines.append("")
        lines.append("Si vous rencontrez d'autres problèmes, veuillez répondre à cet email.")
        lines.append("")
        lines.append("Cordialement,")
        lines.append("Support Automatisé SNOC")

    elif outcome == "failed":
        lines.append(f"Votre demande de {request_type} pour {pos_description} n'a pas pu être traitée automatiquement.")
        if error_message:
            lines.append("")
            lines.append(f"Détails de l'erreur : {error_message}")
        if feedback:
            lines.append("")
            lines.append(f"Complément : {feedback}")
        lines.append("")
        lines.append("Un membre de l'équipe support va prendre en charge cette demande.")
        lines.append("")
        lines.append("Cordialement,")
        lines.append("Support Automatisé SNOC")

    elif outcome == "escalated":
        lines.append(f"Votre demande de {request_type} pour {pos_description} a été transmise à notre équipe support pour examen manuel.")
        if error_message:
            lines.append("")
            lines.append(f"Motif : {error_message}")
        if feedback:
            lines.append("")
            lines.append(f"Complément : {feedback}")
        lines.append("")
        lines.append("Ils vous contacteront sous peu. Aucune action supplémentaire n'est nécessaire de votre part.")
        lines.append("")
        lines.append("Cordialement,")
        lines.append("Support Automatisé SNOC")

    else:
        lines.append(f"Votre demande pour {pos_description} a été reçue et est en cours de traitement.")
        lines.append("")
        lines.append("Si vous avez des questions, veuillez répondre à cet email.")
        lines.append("")
        lines.append("Cordialement,")
        lines.append("Support Automatisé SNOC")

    return "\n".join(lines)
