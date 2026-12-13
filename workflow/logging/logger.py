"""
SNOC Workflow — Structured logging utility.

Provides JSON Lines (JSONL) logging to both the console and a log file.
The main entry point for application code is ``log_event()`` which accepts
a structured event dictionary.

Event schema (from architecture.md):

.. code-block:: json

    {
        "timestamp":    "2026-07-09T14:22:15Z",
        "workflow_id":  "wf_001245",
        "email_id":     "email_000891",
        "node":         "Extraction",
        "action":       "Extract request information",
        "status":       "success",
        "duration_ms":  174,
        "message":      "Extraction completed successfully.",
        "details":      { "fields_extracted": ["request_type", "pos_code"] }
    }
"""

from __future__ import annotations

import json
import logging
import os
import pathlib
from datetime import datetime, timezone
from typing import Any


def get_logger(name: str) -> logging.Logger:
    """Return a configured logger for the given module *name*.

    The logger writes to:

    * **Console** (stdout) at the level specified by ``LOG_LEVEL``.
    * **File** ``logs/workflow.log`` at ``DEBUG`` level in JSONL format.

    The logger is configured once and returned on subsequent calls.

    Args:
        name: Typically ``__name__`` from the calling module.

    Returns:
        A :class:`logging.Logger` instance ready for use.
    """
    logger = logging.getLogger(name)

    # Avoid re-configuring if the logger already has handlers.
    if logger.handlers:
        return logger

    log_level = os.getenv("LOG_LEVEL", "INFO").upper()
    logger.setLevel(log_level)

    formatter = logging.Formatter(
        "%(asctime)s | %(name)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )

    # -- Console handler --------------------------------------------------
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # -- File handler (raw JSONL) -----------------------------------------
    log_path = _ensure_log_dir()
    file_handler = logging.FileHandler(
        log_path,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    # No formatter — log_event() writes pre-formatted JSON lines directly.
    logger.addHandler(file_handler)

    return logger


def log_event(
    logger: logging.Logger,
    event_data: dict[str, Any],
) -> None:
    """Log a structured JSON event to both console and file.

    The *event_data* dictionary should follow the schema:

    =============  ======  ===============================================
    Key            Type    Description
    =============  ======  ===============================================
    timestamp      str     ISO-8601 datetime (auto-filled if omitted)
    workflow_id    str     Unique workflow run identifier
    email_id       str     Email being processed
    node           str     Name of the node that emitted the event
    action         str     Short description of what happened
    status         str     ``"success"`` or ``"failure"``
    duration_ms    int     Execution time in milliseconds
    message        str     Human-readable summary
    details        dict    Optional structured metadata
    =============  ======  ===============================================

    Args:
        logger:     A logger obtained from :func:`get_logger`.
        event_data: Structured event dictionary.
    """
    event_data["timestamp"] = datetime.now(timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%S.%fZ"
    )

    # Serialize the event to a single JSON line; default=str stringifies
    # non-serializable values such as datetimes.
    json_line = json.dumps(event_data, ensure_ascii=False, default=str)

    # Write the raw JSON line to every file handler at DEBUG level.
    for handler in logger.handlers:
        if isinstance(handler, logging.FileHandler):
            handler.emit(
                logging.LogRecord(
                    name=logger.name,
                    level=logging.DEBUG,
                    pathname="",
                    lineno=0,
                    msg=json_line,
                    args=(),
                    exc_info=None,
                )
            )

    # Log a human-readable summary to the console via the logger's normal
    # formatting pipeline.
    status_icon = "✓" if event_data.get("status") == "success" else "✗"
    node = event_data.get("node", "")
    message = event_data.get("message", "")
    action = event_data.get("action", "")
    email_id = event_data.get("email_id", "")
    logger.info(
        "%s [%s] %s — %s (email=%s)",
        status_icon,
        node,
        message,
        action,
        email_id,
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _ensure_log_dir() -> str:
    """Create the ``logs/`` directory at the project root if it does not exist.

    Returns:
        Absolute path to the workflow.log file.
    """
    project_root = pathlib.Path(__file__).resolve().parent.parent.parent
    log_dir = project_root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return str(log_dir / "workflow.log")


