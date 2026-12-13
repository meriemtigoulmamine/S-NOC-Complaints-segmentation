from __future__ import annotations

import time

from workflow.db.queries import fetch_email
from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState

logger = get_logger(__name__)


def resolve_parent_email(state: WorkflowState) -> dict:
    """Verify that the parent email referenced by ``reply_to`` exists.

    Queries the database for the parent email.  If the parent is missing,
    sets ``parent_resolved`` to ``False`` so the workflow can escalate.

    Returns:
        A dict with ``parent_resolved`` flag and ``parent_email_id``.
    """
    start = time.time()
    email_id = state.get("email_id", "unknown")
    reply_to = state.get("reply_to")
    workflow_id = state.get("workflow_id", "unknown")

    # A new request has nothing to resolve — report failure to the graph.
    if not reply_to:
        log_event(
            logger,
            {
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "resolve_parent_email",
                "action": "Resolve parent email reference",
                "status": "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": f"No reply_to field present for email {email_id}",
                "details": {},
            },
        )
        return {"parent_resolved": False, "parent_email_id": None}

    # Look up the original email referenced by this reply.
    parent = fetch_email(reply_to)

    if parent is None:
        log_event(
            logger,
            {
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "resolve_parent_email",
                "action": "Resolve parent email reference",
                "status": "failure",
                "duration_ms": int((time.time() - start) * 1000),
                "message": f"Parent email {reply_to} not found in database",
                "details": {"reply_to": reply_to},
            },
        )
        # Keep the unresolved reference so downstream nodes can escalate with context.
        return {"parent_resolved": False, "parent_email_id": reply_to}

    log_event(
        logger,
        {
            "workflow_id": workflow_id,
            "email_id": email_id,
            "node": "resolve_parent_email",
            "action": "Resolve parent email reference",
            "status": "success",
            "duration_ms": int((time.time() - start) * 1000),
            "message": f"Parent email {reply_to} resolved successfully",
            "details": {
                "reply_to": reply_to,
                "parent_subject": parent.get("subject"),
            },
        },
    )

    # parent_email_id is the reply_to reference itself — the parent's own id.
    return {"parent_resolved": True, "parent_email_id": reply_to}
