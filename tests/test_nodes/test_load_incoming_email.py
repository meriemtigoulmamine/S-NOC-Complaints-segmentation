"""
Tests for ``workflow.nodes.load_incoming_email``.

Covers:
* :func:`load_incoming_email` — reads email from DB and populates state
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

# Graceful import: if the node is not implemented yet, skip the whole module.
try:
    from workflow.nodes.load_incoming_email import load_incoming_email
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)
try:
    from workflow.state import WorkflowState
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


class TestLoadIncomingEmail:
    """Tests for the ``load_incoming_email`` node."""

    # ── Happy path ──────────────────────────────────────────────────────

    @patch("workflow.nodes.load_incoming_email.fetch_email")
    def test_loads_email_successfully(
        self, mock_fetch_email, base_state: WorkflowState, minimal_email: dict
    ):
        """Returns state fields mapped from the database row."""
        mock_fetch_email.return_value = minimal_email

        result = load_incoming_email(base_state)

        assert result["email_id"] == "test_email_001"
        assert result["requester_email"] == "animateur@djezzy.dz"
        assert result["subject"] == "Compte bloqué"
        assert result["body"] == "Merci de débloquer le compte du pdv 82445082"
        assert result["raw_email"] == '"dummy raw message"'
        assert result["timestamp"] == "2026-07-13T10:00:00+00:00"
        assert result["status"] == "received"
        assert result["replies_count"] == 0

    @patch("workflow.nodes.load_incoming_email.fetch_email")
    def test_queries_db_with_email_id(
        self, mock_fetch_email, base_state: WorkflowState, minimal_email: dict
    ):
        """fetch_email is called with the email_id from state."""
        mock_fetch_email.return_value = minimal_email

        load_incoming_email(base_state)

        mock_fetch_email.assert_called_once_with("test_email_001")

    @patch("workflow.nodes.load_incoming_email.fetch_email")
    def test_maps_all_expected_fields(
        self, mock_fetch_email, base_state: WorkflowState, complete_email: dict
    ):
        """All fields from a fully-populated email are correctly mapped."""
        mock_fetch_email.return_value = complete_email

        result = load_incoming_email(base_state)

        assert result["email_id"] == "test_email_002"
        assert result["requester_email"] == "animateur@djezzy.dz"
        assert result["subject"] == "OTP number update"
        assert result["body"] == "Please update OTP number to 055123456 for POS 82445082"
        assert result["raw_email"] == '"dummy raw message"'
        assert result["timestamp"] == "2026-07-13T11:00:00+00:00"
        assert result["status"] == "completed"
        assert result["replies_count"] == 0
        assert result["reply_to"] is None

    @patch("workflow.nodes.load_incoming_email.fetch_email")
    def test_maps_reply_to_and_replies_count(
        self, mock_fetch_email, base_state: WorkflowState
    ):
        """Reply fields are mapped when present in the database row."""
        mock_fetch_email.return_value = {
            "email_id": "test_email_003",
            "requester_email": "animateur@djezzy.dz",
            "subject": "Re: Unlock my account",
            "body": "Following up on this",
            "raw_email": '"dummy"',
            "timestamp": "2026-07-13T12:00:00+00:00",
            "status": "received",
            "replies_count": 1,
            "request_type": None,
            "pos_code": None,
            "pos_name": None,
            "otp_number": None,
            "error_message": None,
            "reply_to": "parent_email_001",
            "region": None,
            "whitelisted": False,
            "feedback": None,
        }

        result = load_incoming_email(base_state)

        assert result["reply_to"] == "parent_email_001"
        assert result["replies_count"] == 1

    # ── Error paths ─────────────────────────────────────────────────────

    @patch("workflow.nodes.load_incoming_email.fetch_email")
    def test_email_not_found_sets_failed_status(
        self, mock_fetch_email, base_state: WorkflowState
    ):
        """When fetch_email returns None, status is set to 'failed'."""
        mock_fetch_email.return_value = None

        result = load_incoming_email(base_state)

        assert result["status"] == "failed"

    def test_missing_email_id_handled_gracefully(self):
        """When email_id is missing/empty, does not raise."""
        state: WorkflowState = WorkflowState(
            email_id="",
            requester_email="",
            subject="",
            body="",
            raw_email="",
            timestamp="",
            status="received",
            replies_count=0,
            whitelisted=False,
            request_type=None,
            pos_code=None,
            pos_name=None,
            otp_number=None,
            error_message=None,
            reply_to=None,
            region=None,
            feedback=None,
        )
        # Should not raise, even with empty email_id
        result = load_incoming_email(state)
        assert isinstance(result, dict)

    # ── Logging ─────────────────────────────────────────────────────────

    @patch("workflow.nodes.load_incoming_email.fetch_email")
    @patch("workflow.nodes.load_incoming_email.log_event")
    def test_logs_success(
        self,
        mock_log_event,
        mock_fetch_email,
        base_state: WorkflowState,
        minimal_email: dict,
    ):
        """Log event on successful email load."""
        mock_fetch_email.return_value = minimal_email

        load_incoming_email(base_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert event["details"]["email_id"] == "test_email_001"
        assert event["details"]["subject"] == "Compte bloqué"

    @patch("workflow.nodes.load_incoming_email.fetch_email")
    @patch("workflow.nodes.load_incoming_email.log_event")
    def test_logs_failure_email_not_found(
        self,
        mock_log_event,
        mock_fetch_email,
        base_state: WorkflowState,
    ):
        """Log event when email is not found in DB."""
        mock_fetch_email.return_value = None

        load_incoming_email(base_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"
        assert "not found" in event["message"].lower()

    @patch("workflow.nodes.load_incoming_email.fetch_email")
    @patch("workflow.nodes.load_incoming_email.log_event")
    def test_log_contains_required_schema_keys(
        self,
        mock_log_event,
        mock_fetch_email,
        base_state: WorkflowState,
        minimal_email: dict,
    ):
        """Log event must contain all keys required by architecture.md."""
        mock_fetch_email.return_value = minimal_email

        load_incoming_email(base_state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "load_incoming_email"
        assert event["action"] == "Load incoming email from database"

    @patch("workflow.nodes.load_incoming_email.fetch_email")
    @patch("workflow.nodes.load_incoming_email.log_event")
    def test_log_contains_required_schema_keys_on_failure(
        self,
        mock_log_event,
        mock_fetch_email,
        base_state: WorkflowState,
    ):
        """Failure log event also contains all required schema keys."""
        mock_fetch_email.return_value = None

        load_incoming_email(base_state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "load_incoming_email"
        assert event["action"] == "Load incoming email from database"

    # ── Edge cases ──────────────────────────────────────────────────────

    @patch("workflow.nodes.load_incoming_email.fetch_email")
    def test_handles_none_values_in_db_row(
        self, mock_fetch_email, base_state: WorkflowState
    ):
        """None values for optional fields are passed through."""
        mock_fetch_email.return_value = {
            "email_id": "test_email_004",
            "requester_email": "user@djezzy.dz",
            "subject": "Test",
            "body": "Body",
            "raw_email": '"dummy"',
            "timestamp": "2026-07-13T10:00:00Z",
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

        result = load_incoming_email(base_state)

        # Optional fields that are None should be represented as-is
        assert result.get("request_type") is None
        assert result.get("pos_code") is None

    @patch("workflow.nodes.load_incoming_email.fetch_email")
    def test_status_received_preserved_on_success(
        self, mock_fetch_email, base_state: WorkflowState, minimal_email: dict
    ):
        """When email is successfully loaded, status from DB is preserved."""
        mock_fetch_email.return_value = minimal_email

        result = load_incoming_email(base_state)

        assert result.get("status") == "received"
