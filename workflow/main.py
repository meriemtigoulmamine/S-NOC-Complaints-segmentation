"""
SNOC LangGraph Workflow — Entry point.

Polls the database for pending emails and runs them through the
LangGraph pipeline.  Each email goes through:

    received → check whitelist → check reply → extract → validate → route → execute

Usage:

    python -m workflow.main
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from workflow.config.settings import (
    POLL_INTERVAL,
    validate as validate_settings,
)
from workflow.db.connection import close_connection, get_connection
from workflow.db.queries import fetch_pending_email, update_status
from workflow.graph import build_graph
from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState

# Module-level logger.
logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """Main entry point for the LangGraph workflow worker.

    The worker loop:

    1. Validates configuration at startup.
    2. Builds (or retrieves) the compiled LangGraph.
    3. Continuously polls the database for pending emails.
    4. Invokes the graph for each pending email.
    5. Logs results and sleeps for ``POLL_INTERVAL`` seconds.
    """
    # -- Startup -----------------------------------------------------------
    validate_settings()
    logger.info(
        "SNOC Workflow starting (poll_interval=%ds)",
        POLL_INTERVAL,
    )

    # Build the compiled graph once; reuse across iterations.
    graph = build_graph()

    # Verify the database is reachable before entering the loop.
    try:
        get_connection()
    except Exception as exc:
        logger.error("Database connection failed: %s", exc)
        raise

    # -- Main polling loop -------------------------------------------------
    logger.info("Entering main polling loop...")

    while True:
        iteration_start = time.time()
        # Unique run identifier used to group all logs for this iteration.
        workflow_id = f"wf_{uuid.uuid4().hex[:10]}"

        try:
            _process_one_pending(workflow_id, graph)
        except KeyboardInterrupt:
            logger.info("Worker interrupted by user. Shutting down.")
            break
        except Exception:
            log_event(
                logger,
                {
                    "workflow_id": workflow_id,
                    "email_id": "unknown",
                    "node": "main_loop",
                    "action": "poll iteration",
                    "status": "failure",
                    "duration_ms": int((time.time() - iteration_start) * 1000),
                    "message": "Unhandled error in main loop iteration.",
                    "details": {},
                },
            )
            logger.exception("Unhandled error in main loop.")

        # Sleep for the remaining time in the polling interval.
        elapsed = time.time() - iteration_start
        sleep_time = max(0, POLL_INTERVAL - elapsed)
        logger.debug(
            "Iteration completed in %.2fs. Sleeping %.2fs...",
            elapsed,
            sleep_time,
        )
        time.sleep(sleep_time)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _build_initial_state(
    email: dict[str, Any],
    workflow_id: str = "",
) -> WorkflowState:
    """Construct a ``WorkflowState`` from a database row.

    All fields present in the database are mapped directly.  Fields that
    have not yet been populated (e.g. ``request_type``, ``feedback``) are
    set to their default values.

    Args:
        email:       Dictionary of column → value from :func:`~workflow.db.queries.fetch_pending_email`.
        workflow_id: Unique identifier for this workflow run.

    Returns:
        A ``WorkflowState`` dict ready for :meth:`graph.invoke`.
    """
    return WorkflowState(
        email_id=email.get("email_id", ""),
        workflow_id=workflow_id,
        request_type=email.get("request_type"),
        pos_code=email.get("pos_code"),
        pos_name=email.get("pos_name"),
        otp_number=email.get("otp_number"),
        error_message=email.get("error_message"),
        requester_email=email.get("requester_email", ""),
        subject=email.get("subject", ""),
        body=email.get("body", ""),
        raw_email=email.get("raw_email", ""),
        timestamp=str(email.get("timestamp", "")),
        status=email.get("status", "received"),
        reply_to=email.get("reply_to"),
        region=email.get("region"),
        whitelisted=bool(email.get("whitelisted", False)),
        validation_passed=False,
        feedback=email.get("feedback"),
        replies_count=int(email.get("replies_count") or 0),
    )


def _process_one_pending(workflow_id: str, graph: Any) -> None:
    """Fetch one pending email and run it through the LangGraph pipeline.

    Args:
        workflow_id: Unique identifier for this workflow run (for logging).
        graph:       The compiled LangGraph instance.
    """
    email = fetch_pending_email()

    if email is None:
        logger.debug("No pending email found. Sleeping...")
        return

    email_id: str = email["email_id"]
    logger.info("Processing email %s (workflow=%s)", email_id, workflow_id)

    # Build initial LangGraph state from the database row.
    initial_state = _build_initial_state(email, workflow_id=workflow_id)

    # Transition to 'processing' status in the database.
    update_status(email_id, "processing")

    # Run the graph.
    start_time = time.time()
    try:
        # thread_id = email_id lets the checkpointer key each run by email.
        final_state: WorkflowState = graph.invoke(
    initial_state,
    config={"configurable": {"thread_id": email_id}},
)
        duration_ms = int((time.time() - start_time) * 1000)

        log_event(
            logger,
            {
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "graph",
                "action": "full workflow invocation",
                "status": "success",
                "duration_ms": duration_ms,
                "message": f"Workflow completed with status: {final_state.get('status', 'unknown')}",
                "details": {
                    "final_status": final_state.get("status"),
                    "request_type": final_state.get("request_type"),
                },
            },
        )
        logger.info(
            "Email %s processed in %dms — final status: %s",
            email_id,
            duration_ms,
            final_state.get("status"),
        )
    except Exception:
        duration_ms = int((time.time() - start_time) * 1000)
        log_event(
            logger,
            {
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "graph",
                "action": "full workflow invocation",
                "status": "failure",
                "duration_ms": duration_ms,
                "message": "Workflow execution raised an exception.",
                "details": {},
            },
        )
        logger.exception("Workflow execution failed for email %s", email_id)
        # Mark as failed in the DB so the email is not retried on the next poll.
        update_status(email_id, "failed")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("Worker stopped by user.")
    finally:
        close_connection()
        logger.info("Worker shut down.")
