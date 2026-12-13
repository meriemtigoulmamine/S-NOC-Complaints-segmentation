"""
Tests for ``workflow.nodes.password_reset_handler``.

Covers:
* :func:`password_reset_handler` — the LangGraph node that calls SNOC password reset
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

try:
    from workflow.nodes.password_reset_handler import password_reset_handler
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)
try:
    from workflow.state import WorkflowState
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


class TestPasswordResetHandler:
    """Tests for the ``password_reset_handler`` node."""

    # ── Happy path ──────────────────────────────────────────────────────

    # Verify snoc_client.reset_password receives the expected arguments.
    @patch("workflow.nodes.password_reset_handler.snoc_client")
    def test_calls_reset_password(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Calls snoc_client.reset_password with pos_code."""
        mock_snoc_client.reset_password.return_value = {
            "success": True,
            "message": "Password reset successfully",
        }

        password_reset_handler(extracted_state)

        mock_snoc_client.reset_password.assert_called_once_with(
            pos_code="82445082",
            email="animateur@djezzy.dz",
        )

    # SNOC success must map to status "completed".
    @patch("workflow.nodes.password_reset_handler.snoc_client")
    def test_returns_completed_on_success(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Returns status='completed' when SNOC call succeeds."""
        mock_snoc_client.reset_password.return_value = {
            "success": True,
            "message": "Password reset successfully",
        }

        result = password_reset_handler(extracted_state)

        assert result["status"] == "completed"

    # SNOC business failure must map to status "failed".
    @patch("workflow.nodes.password_reset_handler.snoc_client")
    def test_returns_failed_on_snoc_error(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Returns status='failed' when SNOC call returns failure."""
        mock_snoc_client.reset_password.return_value = {
            "success": False,
            "message": "POS code not found in system",
        }

        result = password_reset_handler(extracted_state)

        assert result["status"] == "failed"

    # SNOC exceptions must be caught, not propagated to the workflow.
    @patch("workflow.nodes.password_reset_handler.snoc_client")
    def test_does_not_raise_on_snoc_exception(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Handles SNOC service exception gracefully, returns failed status."""
        mock_snoc_client.reset_password.side_effect = Exception("Connection timeout")

        result = password_reset_handler(extracted_state)

        assert result["status"] == "failed"

    # ── Logging ─────────────────────────────────────────────────────────

    # Successful password reset must emit a success log event.
    @patch("workflow.nodes.password_reset_handler.snoc_client")
    @patch("workflow.nodes.password_reset_handler.log_event")
    def test_logs_success(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event on successful password reset."""
        mock_snoc_client.reset_password.return_value = {
            "success": True,
            "message": "Password reset successfully",
        }

        password_reset_handler(extracted_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert "password" in event["message"].lower()

    # Failed password reset must emit a failure log event.
    @patch("workflow.nodes.password_reset_handler.snoc_client")
    @patch("workflow.nodes.password_reset_handler.log_event")
    def test_logs_failure(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event when SNOC password reset fails."""
        mock_snoc_client.reset_password.return_value = {
            "success": False,
            "message": "POS code not found in system",
        }

        password_reset_handler(extracted_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"
        assert "not found" in event["message"].lower()

    # Log event must carry all keys required by architecture.md.
    @patch("workflow.nodes.password_reset_handler.snoc_client")
    @patch("workflow.nodes.password_reset_handler.log_event")
    def test_log_contains_required_schema_keys(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event must contain all keys required by architecture.md."""
        mock_snoc_client.reset_password.return_value = {
            "success": True,
            "message": "Password reset successfully",
        }

        password_reset_handler(extracted_state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "password_reset_handler"
        assert event["action"] == "Reset password"

    # SNOC exceptions must still produce a failure log event.
    @patch("workflow.nodes.password_reset_handler.snoc_client")
    @patch("workflow.nodes.password_reset_handler.log_event")
    def test_logs_snoc_exception(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event when SNOC service raises an exception."""
        mock_snoc_client.reset_password.side_effect = Exception("Service unavailable")

        password_reset_handler(extracted_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"
        assert "Service unavailable" in event["message"]

    # ── Edge cases ──────────────────────────────────────────────────────

    # Missing pos_code must not crash the node.
    @patch("workflow.nodes.password_reset_handler.snoc_client")
    def test_missing_pos_code_handled_gracefully(
        self, mock_snoc_client, base_state: WorkflowState
    ):
        """Missing pos_code does not crash the node."""
        # base_state has pos_code=None
        mock_snoc_client.reset_password.return_value = {
            "success": False,
            "message": "POS code is required",
        }

        result = password_reset_handler(base_state)

        assert result["status"] == "failed"

    # Missing pos_code must produce a failure log event.
    @patch("workflow.nodes.password_reset_handler.snoc_client")
    @patch("workflow.nodes.password_reset_handler.log_event")
    def test_logs_missing_pos_code(
        self,
        mock_log_event,
        mock_snoc_client,
        base_state: WorkflowState,
    ):
        """Logs a meaningful message when pos_code is missing."""
        mock_snoc_client.reset_password.return_value = {
            "success": False,
            "message": "POS code is required",
        }

        password_reset_handler(base_state)

        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"

    # Empty string pos_code must not crash the node either.
    @patch("workflow.nodes.password_reset_handler.snoc_client")
    def test_empty_pos_code_handled_gracefully(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Empty string pos_code does not crash the node."""
        mock_snoc_client.reset_password.return_value = {
            "success": False,
            "message": "POS code is required",
        }

        state = WorkflowState(**{**extracted_state, "pos_code": ""})
        result = password_reset_handler(state)

        assert result["status"] == "failed"

    # Missing email_id must not crash the node.
    @patch("workflow.nodes.password_reset_handler.snoc_client")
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
            request_type="Password Reset",
            pos_code="82445082",
            pos_name="Kiosque Al Djazair",
            otp_number=None,
            error_message=None,
            reply_to=None,
            region="Alger",
            feedback=None,
        )
        mock_snoc_client.reset_password.return_value = {
            "success": True,
            "message": "Password reset successfully",
        }

        result = password_reset_handler(state)

        assert result["status"] == "completed"
