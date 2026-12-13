"""
Tests for ``workflow.main``.

Covers:
* :func:`_build_initial_state` — constructs WorkflowState from a DB row
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from workflow.main import _build_initial_state
from workflow.state import WorkflowState


class TestBuildInitialState:
    """Tests for the ``_build_initial_state`` helper."""

    def test_maps_all_fields_from_email(self, minimal_email: dict):
        """All 17 fields from the DB row are mapped to WorkflowState keys."""
        state = _build_initial_state(minimal_email)

        assert state["email_id"] == "test_email_001"
        assert state["requester_email"] == "animateur@djezzy.dz"
        assert state["subject"] == "Compte bloqué"
        assert state["body"] == "Merci de débloquer le compte du pdv 82445082"
        assert state["raw_email"] == '"dummy raw message"'
        assert state["timestamp"] == "2026-07-13T10:00:00+00:00"
        assert state["status"] == "received"
        assert state["replies_count"] == 0
        assert state["whitelisted"] is False

        # Optional fields default to None
        assert state["request_type"] is None
        assert state["pos_code"] is None
        assert state["pos_name"] is None
        assert state["otp_number"] is None
        assert state["error_message"] is None
        assert state["reply_to"] is None
        assert state["region"] is None
        assert state["feedback"] is None

    def test_maps_from_fully_populated_email(self, complete_email: dict):
        """All populated fields are correctly mapped."""
        state = _build_initial_state(complete_email)

        assert state["request_type"] == "OTP Issue"
        assert state["pos_code"] == "82445082"
        assert state["pos_name"] == "Kiosque Al Djazair"
        assert state["otp_number"] == "055123456"
        assert state["status"] == "completed"
        assert state["whitelisted"] is True
        assert state["region"] == "Alger"

    def test_defaults_for_missing_fields(self):
        """Missing keys in the email dict get sensible defaults."""
        email: dict = {}
        state = _build_initial_state(email)

        assert state["email_id"] == ""
        assert state["requester_email"] == ""
        assert state["subject"] == ""
        assert state["body"] == ""
        assert state["status"] == "received"
        assert state["replies_count"] == 0
        assert state["whitelisted"] is False

        # Optional fields default to None
        none_fields = [
            "request_type", "pos_code", "pos_name", "otp_number",
            "error_message", "reply_to", "region", "feedback",
        ]
        for field in none_fields:
            assert state[field] is None, f"{field} should be None"

    def test_timestamp_casted_to_string(self):
        """timestamp is always a string, even if DB returns datetime."""
        dt = datetime(2026, 7, 13, 10, 0, 0, tzinfo=timezone.utc)
        email = {"timestamp": dt}
        state = _build_initial_state(email)
        assert isinstance(state["timestamp"], str)
        assert "2026" in state["timestamp"]

    def test_replies_count_casted_to_int(self):
        """replies_count is always an int, even if DB returns string."""
        email = {"replies_count": "3"}
        state = _build_initial_state(email)
        assert state["replies_count"] == 3
        assert isinstance(state["replies_count"], int)

    def test_whitelisted_casted_to_bool(self):
        """whitelisted is always a bool."""
        email = {"whitelisted": True}
        state = _build_initial_state(email)
        assert state["whitelisted"] is True

        email = {"whitelisted": False}
        state = _build_initial_state(email)
        assert state["whitelisted"] is False

        email = {"whitelisted": 1}
        state = _build_initial_state(email)
        assert state["whitelisted"] is True

        email = {"whitelisted": 0}
        state = _build_initial_state(email)
        assert state["whitelisted"] is False

    # ── Documented edge cases / potential bugs ──────────────────────────

    def test_whitelisted_string_false_is_truthy(self):
        """``bool('false')`` is ``True`` in Python — known edge case.

        If the DB returns the string ``'false'`` (e.g. from a text column
        or misconfigured ORM), the current code will treat it as
        whitelisted=True.
        """
        email = {"whitelisted": "false"}
        state = _build_initial_state(email)
        # This is current behavior, not necessarily correct.
        # The DB schema uses BOOLEAN so this shouldn't happen in practice.
        assert state["whitelisted"] is True  # known quirk

    def test_replies_count_none_raises_type_error(self):
        """``int(None)`` raises ``TypeError`` — known bug.

        If the DB returns ``None`` for replies_count (e.g. from a LEFT JOIN
        or a NULL column), ``_build_initial_state`` will crash.
        """
        email = {"replies_count": None}
        with pytest.raises(TypeError):
            _build_initial_state(email)

    def test_whitelisted_none_is_false(self):
        """``bool(None)`` is ``False`` — works by accident."""
        email = {"whitelisted": None}
        state = _build_initial_state(email)
        assert state["whitelisted"] is False
