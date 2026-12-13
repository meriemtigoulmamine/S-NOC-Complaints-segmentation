"""
Tests for ``workflow.nodes.otp_handler``.

Covers:
* :func:`otp_handler` — the LangGraph node that calls SNOC OTP update
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

try:
    from workflow.nodes.otp_handler import otp_handler
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)
try:
    from workflow.state import WorkflowState
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


class TestOTPHandler:
    """Tests for the ``otp_handler`` node."""

    # ── Happy path ──────────────────────────────────────────────────────

    # Verify snoc_client.update_otp receives the expected arguments.
    @patch("workflow.nodes.otp_handler.snoc_client")
    def test_calls_update_otp(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Calls snoc_client.update_otp with pos_code and otp_number."""
        mock_snoc_client.update_otp.return_value = {
            "success": True,
            "message": "OTP updated successfully",
        }

        state = WorkflowState(**{**extracted_state, "otp_number": "055123456"})
        otp_handler(state)

        mock_snoc_client.update_otp.assert_called_once_with(
            pos_code="82445082",
            otp_number="055123456",
        )

    # SNOC success must map to status "completed".
    @patch("workflow.nodes.otp_handler.snoc_client")
    def test_returns_completed_on_success(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Returns status='completed' when SNOC call succeeds."""
        mock_snoc_client.update_otp.return_value = {
            "success": True,
            "message": "OTP updated successfully",
        }

        state = WorkflowState(**{**extracted_state, "otp_number": "055123456"})
        result = otp_handler(state)

        assert result["status"] == "completed"

    # SNOC business failure must map to status "failed".
    @patch("workflow.nodes.otp_handler.snoc_client")
    def test_returns_failed_on_snoc_error(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Returns status='failed' when SNOC call returns failure."""
        mock_snoc_client.update_otp.return_value = {
            "success": False,
            "message": "Invalid phone number format",
        }

        state = WorkflowState(**{**extracted_state, "otp_number": "055123456"})
        result = otp_handler(state)

        assert result["status"] == "failed"

    # SNOC exceptions must be caught, not propagated to the workflow.
    @patch("workflow.nodes.otp_handler.snoc_client")
    def test_does_not_raise_on_snoc_exception(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Handles SNOC service exception gracefully, returns failed status."""
        mock_snoc_client.update_otp.side_effect = Exception("Connection timeout")

        state = WorkflowState(**{**extracted_state, "otp_number": "055123456"})
        result = otp_handler(state)

        assert result["status"] == "failed"

    # ── Logging ─────────────────────────────────────────────────────────

    # Successful OTP update must emit a success log event.
    @patch("workflow.nodes.otp_handler.snoc_client")
    @patch("workflow.nodes.otp_handler.log_event")
    def test_logs_success(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event on successful OTP update."""
        mock_snoc_client.update_otp.return_value = {
            "success": True,
            "message": "OTP updated successfully",
        }

        state = WorkflowState(**{**extracted_state, "otp_number": "055123456"})
        otp_handler(state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert "OTP" in event["message"]

    # Failed OTP update must emit a failure log event.
    @patch("workflow.nodes.otp_handler.snoc_client")
    @patch("workflow.nodes.otp_handler.log_event")
    def test_logs_failure(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event when SNOC OTP update fails."""
        mock_snoc_client.update_otp.return_value = {
            "success": False,
            "message": "Invalid phone number format",
        }

        state = WorkflowState(**{**extracted_state, "otp_number": "055123456"})
        otp_handler(state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"
        assert "Invalid phone number" in event["message"]

    # Log event must carry all keys required by architecture.md.
    @patch("workflow.nodes.otp_handler.snoc_client")
    @patch("workflow.nodes.otp_handler.log_event")
    def test_log_contains_required_schema_keys(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event must contain all keys required by architecture.md."""
        mock_snoc_client.update_otp.return_value = {
            "success": True,
            "message": "OTP updated successfully",
        }

        state = WorkflowState(**{**extracted_state, "otp_number": "055123456"})
        otp_handler(state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "otp_handler"
        assert event["action"] == "Update OTP number"

    # SNOC exceptions must still produce a failure log event.
    @patch("workflow.nodes.otp_handler.snoc_client")
    @patch("workflow.nodes.otp_handler.log_event")
    def test_logs_snoc_exception(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event when SNOC service raises an exception."""
        mock_snoc_client.update_otp.side_effect = Exception("Service unavailable")

        state = WorkflowState(**{**extracted_state, "otp_number": "055123456"})
        otp_handler(state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"
        assert "Service unavailable" in event["message"]

    # ── Edge cases ──────────────────────────────────────────────────────

    # Missing otp_number must not crash the node.
    @patch("workflow.nodes.otp_handler.snoc_client")
    def test_missing_otp_number_handled_gracefully(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Missing otp_number does not crash the node."""
        # extracted_state has otp_number=None
        mock_snoc_client.update_otp.return_value = {
            "success": False,
            "message": "Phone number is required",
        }

        result = otp_handler(extracted_state)

        assert result["status"] == "failed"

    # Missing otp_number must produce a failure log event.
    @patch("workflow.nodes.otp_handler.snoc_client")
    @patch("workflow.nodes.otp_handler.log_event")
    def test_logs_missing_otp_number(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Logs a meaningful message when otp_number is missing."""
        mock_snoc_client.update_otp.return_value = {
            "success": False,
            "message": "Phone number is required",
        }

        otp_handler(extracted_state)

        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"

    # Empty string otp_number must not crash the node either.
    @patch("workflow.nodes.otp_handler.snoc_client")
    def test_empty_otp_number_handled_gracefully(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Empty string otp_number does not crash the node."""
        mock_snoc_client.update_otp.return_value = {
            "success": False,
            "message": "Phone number is required",
        }

        state = WorkflowState(**{**extracted_state, "otp_number": ""})
        result = otp_handler(state)

        assert result["status"] == "failed"

    # Missing email_id must not crash the node.
    @patch("workflow.nodes.otp_handler.snoc_client")
    def test_unknown_email_id_does_not_crash(
        self, mock_snoc_client
    ):
        """Missing email_id doesn't crash the node."""
        state: WorkflowState = WorkflowState(
            email_id="",
            requester_email="",
            subject="",
            body="",
            raw_email="",
            timestamp="",
            status="processing",
            replies_count=0,
            whitelisted=True,
            request_type="OTP Issue",
            pos_code="82445082",
            pos_name="Kiosque Al Djazair",
            otp_number="055123456",
            error_message=None,
            reply_to=None,
            region="Alger",
            feedback=None,
        )
        mock_snoc_client.update_otp.return_value = {
            "success": True,
            "message": "OTP updated successfully",
        }

        result = otp_handler(state)

        assert result["status"] == "completed"
