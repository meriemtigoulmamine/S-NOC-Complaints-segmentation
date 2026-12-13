"""
Tests for ``workflow.nodes.account_unlock_handler``.

Covers:
* :func:`account_unlock_handler` — the LangGraph node that calls SNOC account unlock
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

try:
    from workflow.nodes.account_unlock_handler import account_unlock_handler
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)
try:
    from workflow.state import WorkflowState
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


class TestAccountUnlockHandler:
    """Tests for the ``account_unlock_handler`` node."""

    # ── Happy path ──────────────────────────────────────────────────────

    # Verify snoc_client.unlock_account receives the expected arguments.
    @patch("workflow.nodes.account_unlock_handler.snoc_client")
    def test_calls_unlock_account(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Calls snoc_client.unlock_account with pos_code."""
        mock_snoc_client.unlock_account.return_value = {
            "success": True,
            "message": "Account unlocked successfully",
        }

        account_unlock_handler(extracted_state)

        mock_snoc_client.unlock_account.assert_called_once_with(
            pos_code="82445082",
            region=None,
        )

    # SNOC success must map to status "completed".
    @patch("workflow.nodes.account_unlock_handler.snoc_client")
    def test_returns_completed_on_success(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Returns status='completed' when SNOC call succeeds."""
        mock_snoc_client.unlock_account.return_value = {
            "success": True,
            "message": "Account unlocked successfully",
        }

        result = account_unlock_handler(extracted_state)

        assert result["status"] == "completed"

    # SNOC business failure must map to status "failed".
    @patch("workflow.nodes.account_unlock_handler.snoc_client")
    def test_returns_failed_on_snoc_error(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Returns status='failed' when SNOC call returns failure."""
        mock_snoc_client.unlock_account.return_value = {
            "success": False,
            "message": "POS account not locked",
        }

        result = account_unlock_handler(extracted_state)

        assert result["status"] == "failed"

    # SNOC exceptions must be caught, not propagated to the workflow.
    @patch("workflow.nodes.account_unlock_handler.snoc_client")
    def test_does_not_raise_on_snoc_exception(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Handles SNOC service exception gracefully, returns failed status."""
        mock_snoc_client.unlock_account.side_effect = Exception("Connection timeout")

        result = account_unlock_handler(extracted_state)

        assert result["status"] == "failed"

    # ── Logging ─────────────────────────────────────────────────────────

    # Successful account unlock must emit a success log event.
    @patch("workflow.nodes.account_unlock_handler.snoc_client")
    @patch("workflow.nodes.account_unlock_handler.log_event")
    def test_logs_success(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event on successful account unlock."""
        mock_snoc_client.unlock_account.return_value = {
            "success": True,
            "message": "Account unlocked successfully",
        }

        account_unlock_handler(extracted_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert "unlock" in event["message"].lower()

    # Failed account unlock must emit a failure log event.
    @patch("workflow.nodes.account_unlock_handler.snoc_client")
    @patch("workflow.nodes.account_unlock_handler.log_event")
    def test_logs_failure(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event when SNOC account unlock fails."""
        mock_snoc_client.unlock_account.return_value = {
            "success": False,
            "message": "POS account not locked",
        }

        account_unlock_handler(extracted_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"
        assert "not locked" in event["message"].lower()

    # Log event must carry all keys required by architecture.md.
    @patch("workflow.nodes.account_unlock_handler.snoc_client")
    @patch("workflow.nodes.account_unlock_handler.log_event")
    def test_log_contains_required_schema_keys(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event must contain all keys required by architecture.md."""
        mock_snoc_client.unlock_account.return_value = {
            "success": True,
            "message": "Account unlocked successfully",
        }

        account_unlock_handler(extracted_state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "account_unlock_handler"
        assert event["action"] == "Unlock account"

    # SNOC exceptions must still produce a failure log event.
    @patch("workflow.nodes.account_unlock_handler.snoc_client")
    @patch("workflow.nodes.account_unlock_handler.log_event")
    def test_logs_snoc_exception(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event when SNOC service raises an exception."""
        mock_snoc_client.unlock_account.side_effect = Exception("Service unavailable")

        account_unlock_handler(extracted_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"
        assert "Service unavailable" in event["message"]

    # ── Edge cases ──────────────────────────────────────────────────────

    # Missing pos_code must not crash the node.
    @patch("workflow.nodes.account_unlock_handler.snoc_client")
    def test_missing_pos_code_handled_gracefully(
        self, mock_snoc_client, base_state: WorkflowState
    ):
        """Missing pos_code does not crash the node."""
        # base_state has pos_code=None
        mock_snoc_client.unlock_account.return_value = {
            "success": False,
            "message": "POS code is required",
        }

        result = account_unlock_handler(base_state)

        assert result["status"] == "failed"

    # Missing pos_code must produce a failure log event.
    @patch("workflow.nodes.account_unlock_handler.snoc_client")
    @patch("workflow.nodes.account_unlock_handler.log_event")
    def test_logs_missing_pos_code(
        self,
        mock_log_event,
        mock_snoc_client,
        base_state: WorkflowState,
    ):
        """Logs a meaningful message when pos_code is missing."""
        mock_snoc_client.unlock_account.return_value = {
            "success": False,
            "message": "POS code is required",
        }

        account_unlock_handler(base_state)

        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"

    # Empty string pos_code must not crash the node either.
    @patch("workflow.nodes.account_unlock_handler.snoc_client")
    def test_empty_pos_code_handled_gracefully(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Empty string pos_code does not crash the node."""
        mock_snoc_client.unlock_account.return_value = {
            "success": False,
            "message": "POS code is required",
        }

        state = WorkflowState(**{**extracted_state, "pos_code": ""})
        result = account_unlock_handler(state)

        assert result["status"] == "failed"

    # Missing email_id must not crash the node.
    @patch("workflow.nodes.account_unlock_handler.snoc_client")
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
            request_type="Unlock Account",
            pos_code="82445082",
            pos_name="Kiosque Al Djazair",
            otp_number=None,
            error_message=None,
            reply_to=None,
            region="Alger",
            feedback=None,
        )
        mock_snoc_client.unlock_account.return_value = {
            "success": True,
            "message": "Account unlocked successfully",
        }

        result = account_unlock_handler(state)

        assert result["status"] == "completed"
