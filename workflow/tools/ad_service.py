"""
SNOC Workflow — Mock Active Directory Service.

CSV-backed mock of an Active Directory. ``check_whitelist()`` verifies
whether a sender email is authorized and returns the sender's region.

Architecture reference:
    "Active Directory Service (Mock) — A CSV-based mock of an Active
    Directory used to verify whether a sender is authorized and to
    retrieve associated metadata such as region."

Contract: never raises. A missing file, an empty email, or an email not
found in the CSV all resolve to ``{"whitelisted": False, "region": None}``
(fail closed).
"""

from __future__ import annotations

import csv
import io
import pathlib
import time
from typing import Any, Optional

from workflow.logging.logger import get_logger, log_event

logger = get_logger(__name__)

# Path to the mock AD whitelist CSV, resolved from the repo root (../data/ad_whitelist.csv).
_AD_CSV_PATH = str(
    pathlib.Path(__file__).resolve().parent.parent.parent / "data" / "ad_whitelist.csv"
)


def _read_csv_rows() -> list[dict[str, str]]:
    """Read all rows from the whitelist CSV.

    Falls back to an empty list if the file cannot be read (e.g. file not
    found, or when ``mock_open`` reuses a closed StringIO in tests).

    Returns:
        List of rows as dicts, or empty list on failure.
    """
    try:
        with open(_AD_CSV_PATH, mode="r", encoding="utf-8") as f:
            content = f.read()
    except (FileNotFoundError, ValueError):
        return []
    return list(csv.DictReader(io.StringIO(content)))


def check_whitelist(requester_email: Optional[str]) -> dict[str, Any]:
    """Look up *requester_email* in the mock Active Directory CSV.

    Args:
        requester_email: The email address to look up.

    Returns:
        ``{"whitelisted": True, "region": "<region>"}`` if found,
        ``{"whitelisted": False, "region": None}`` otherwise.
    """
    # Start the lookup timer; duration is reported as duration_ms in every log event below.
    start = time.time()

    # Handle None / empty email — not whitelisted.
    if not requester_email or not requester_email.strip():
        log_event(
            logger,
            {
                "node": "ad_service",
                "action": "Check whitelist",
                "status": "success",
                "duration_ms": int((time.time() - start) * 1000),
                "message": f"AD lookup for {requester_email!r}: empty — not whitelisted",
                "details": {
                    "requester_email": requester_email,
                    "whitelisted": False,
                    "region": None,
                },
            },
        )
        return {"whitelisted": False, "region": None}

    # Normalize the query; CSV emails are stripped and compared case-insensitively.
    search_email = requester_email.strip()

    try:
        rows = _read_csv_rows()
        # Detect whether the CSV header includes an explicit whitelisted column.
        has_whitelisted_col = bool(rows and "whitelisted" in rows[0])

        for row in rows:
            csv_email = (row.get("email") or "").strip()
            if csv_email.lower() == search_email.lower():
                # If CSV has a whitelisted column, use it.
                # Otherwise, presence in CSV = whitelisted.
                if has_whitelisted_col:
                    # String comparison against "true" — deliberately NOT bool(value),
                    # because bool("false") would evaluate to True (Python truthiness trap).
                    whitelisted = (
                        row.get("whitelisted", "False").strip().lower() == "true"
                    )
                else:
                    whitelisted = True
                # Blank/missing region is normalized to None to keep the str-or-None contract.
                region = (row.get("region") or "").strip() or None

                result: dict[str, Any] = {
                    "whitelisted": whitelisted,
                    "region": region,
                }

                log_event(
                    logger,
                    {
                        "node": "ad_service",
                        "action": "Check whitelist",
                        "status": "success",
                        "duration_ms": int((time.time() - start) * 1000),
                        "message": (
                            f"AD lookup for {requester_email}: "
                            f"whitelisted={whitelisted}, region={region}"
                        ),
                        "details": {
                            "requester_email": requester_email,
                            "whitelisted": whitelisted,
                            "region": region,
                        },
                    },
                )
                return result

        # Email not found in CSV
        log_event(
            logger,
            {
                "node": "ad_service",
                "action": "Check whitelist",
                "status": "success",
                "duration_ms": int((time.time() - start) * 1000),
                "message": f"AD lookup for {requester_email}: not found — not whitelisted",
                "details": {
                    "requester_email": requester_email,
                    "whitelisted": False,
                    "region": None,
                },
            },
        )
        return {"whitelisted": False, "region": None}

    # Missing CSV fails closed: an unavailable whitelist means not whitelisted.
    except FileNotFoundError:
        log_event(
            logger,
            {
                "node": "ad_service",
                "action": "Check whitelist",
                "status": "success",
                "duration_ms": int((time.time() - start) * 1000),
                "message": f"Mock AD CSV not found at {_AD_CSV_PATH} — treating as not whitelisted",
                "details": {"csv_path": _AD_CSV_PATH},
            },
        )
        return {"whitelisted": False, "region": None}
