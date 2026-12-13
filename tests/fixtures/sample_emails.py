"""
Sample email data for use in tests.

These dictionaries match the structure returned by
``workflow.db.queries.fetch_email`` and
``workflow.db.queries.fetch_pending_email`` — i.e. a flat
column → value mapping corresponding to the ``emails`` table.
"""

from __future__ import annotations

from typing import Any

# ---------------------------------------------------------------------------
# A minimal, valid email row (as returned by fetch_email / fetch_pending_email)
# ---------------------------------------------------------------------------
# Freshly inserted row: status "received", all extraction fields still None.
# Note: email_id is a plain string here (fixtures do not use real UUIDs) and
# timestamps are ISO-8601 strings, matching what the query functions return.

MINIMAL_EMAIL: dict[str, Any] = {
    "email_id": "test_email_001",
    "requester_email": "animateur@djezzy.dz",
    "subject": "Compte bloqué",
    "body": "Merci de débloquer le compte du pdv 82445082",
    "raw_email": '"dummy raw message"',
    "timestamp": "2026-07-13T10:00:00+00:00",
    "status": "received",
    "replies_count": 0,
    "request_type": None,
    "pos_code": None,
    "pos_name": None,
    "otp_number": None,
    "error_message": None,
    "reply_to": None,
    "region": None,
    "whitelisted": False,
    "feedback": None,
}

# ---------------------------------------------------------------------------
# A fully populated email row (after successful processing)
# ---------------------------------------------------------------------------
# Whitelisted sender, all extraction fields filled, terminal status "completed".

COMPLETE_EMAIL: dict[str, Any] = {
    "email_id": "test_email_002",
    "requester_email": "animateur@djezzy.dz",
    "subject": "OTP number update",
    "body": "Please update OTP number to 055123456 for POS 82445082",
    "raw_email": '"dummy raw message"',
    "timestamp": "2026-07-13T11:00:00+00:00",
    "status": "completed",
    "replies_count": 0,
    "request_type": "OTP Issue",
    "pos_code": "82445082",
    "pos_name": "Kiosque Al Djazair",
    "otp_number": "055123456",
    "error_message": None,
    "reply_to": None,
    "region": "Alger",
    "whitelisted": True,
    "feedback": None,
}

# ---------------------------------------------------------------------------
# A parent email row (for reply-chain tests)
# ---------------------------------------------------------------------------
# Parent request with feedback set and replies_count=1, simulating an in-flight
# reply chain that a child reply should continue.

PARENT_EMAIL: dict[str, Any] = {
    "email_id": "parent_email_001",
    "requester_email": "animateur@djezzy.dz",
    "subject": "Unlock my account",
    "body": "POS 82445082 is locked, please unlock",
    "raw_email": '"dummy raw message"',
    "timestamp": "2026-07-12T09:00:00+00:00",
    "status": "waiting_for_user",
    "replies_count": 1,
    "request_type": "Unlock Account",
    "pos_code": "82445082",
    "pos_name": "Kiosque Al Djazair",
    "otp_number": None,
    "error_message": None,
    "reply_to": None,
    "region": "Alger",
    "whitelisted": True,
    "feedback": "OTP number is missing",
}
