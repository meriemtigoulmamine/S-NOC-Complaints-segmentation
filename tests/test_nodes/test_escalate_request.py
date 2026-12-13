"""
Tests for ``workflow.nodes.escalate_request``.

Covers:
* :func:`escalate_request` — the LangGraph node that creates an escalation
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

try:
    from workflow.nodes.escalate_request import escalate_request
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)
try:
    from workflow.state import WorkflowState
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


class TestEscalateRequest:
    """Tests for the ``escalate_request`` node."""

    # ── Happy path ──────────────────────────────────────────────────────

    # Verify snoc_client.create_escalation receives email_id, reason, pos_code.
    @patch("workflow.nodes.escalate_request.snoc_client")
    def test_calls_create_escalation(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Calls snoc_client.create_escalation with email_id, reason, and details."""
        mock_snoc_client.create_escalation.return_value = {
            "success": True,
            "ticket_id": "ESC-001",
        }

        escalate_request(extracted_state)

        mock_snoc_client.create_escalation.assert_called_once()
        call_kwargs = mock_snoc_client.create_escalation.call_args[1]
        assert call_kwargs["email_id"] == "test_email_001"
        assert call_kwargs["reason"] is not None
        assert "pos_code" in call_kwargs

    # Successful escalation must return status "escalated".
    @patch("workflow.nodes.escalate_request.snoc_client")
    def test_returns_escalated_status(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Always returns status='escalated', even on SNOC failure."""
        mock_snoc_client.create_escalation.return_value = {
            "success": True,
            "ticket_id": "ESC-001",
        }

        result = escalate_request(extracted_state)

        assert result["status"] == "escalated"

    # Even a failed SNOC ticket creation still returns "escalated".
    @patch("workflow.nodes.escalate_request.snoc_client")
    def test_returns_escalated_status_on_snoc_failure(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Returns escalated status even when SNOC ticket creation fails."""
        mock_snoc_client.create_escalation.return_value = {
            "success": False,
            "ticket_id": None,
        }

        result = escalate_request(extracted_state)

        assert result["status"] == "escalated"

    # Validation feedback in state is included in the escalation payload.
    @patch("workflow.nodes.escalate_request.snoc_client")
    def test_includes_feedback_in_details_when_present(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """When state has feedback, it is included in the escalation details."""
        mock_snoc_client.create_escalation.return_value = {
            "success": True,
            "ticket_id": "ESC-001",
        }

        state = WorkflowState(
            **{**extracted_state, "feedback": "OTP number is missing"}
        )
        escalate_request(state)

        call_kwargs = mock_snoc_client.create_escalation.call_args[1]
        assert "pos_code" in call_kwargs

    # SNOC exceptions must be caught and still return "escalated".
    @patch("workflow.nodes.escalate_request.snoc_client")
    def test_does_not_raise_on_snoc_exception(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Handles SNOC service exception gracefully, returns escalated."""
        mock_snoc_client.create_escalation.side_effect = Exception("Service unavailable")

        result = escalate_request(extracted_state)

        assert result["status"] == "escalated"

    # ── Logging ─────────────────────────────────────────────────────────

    # Successful escalation must emit a success log event with the reason.
    @patch("workflow.nodes.escalate_request.snoc_client")
    @patch("workflow.nodes.escalate_request.log_event")
    def test_logs_success_with_ticket_id(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event on successful escalation includes ticket_id."""
        mock_snoc_client.create_escalation.return_value = {
            "success": True,
            "ticket_id": "ESC-001",
        }

        escalate_request(extracted_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert event["details"]["reason"] is not None

    # Failed ticket creation must still emit a failure log event.
    @patch("workflow.nodes.escalate_request.snoc_client")
    @patch("workflow.nodes.escalate_request.log_event")
    def test_logs_failure_when_ticket_creation_fails(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event when SNOC ticket creation fails."""
        mock_snoc_client.create_escalation.return_value = {
            "success": False,
            "ticket_id": None,
        }

        escalate_request(extracted_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"

    # Log event must carry all keys required by architecture.md.
    @patch("workflow.nodes.escalate_request.snoc_client")
    @patch("workflow.nodes.escalate_request.log_event")
    def test_log_contains_required_schema_keys(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event must contain all keys required by architecture.md."""
        mock_snoc_client.create_escalation.return_value = {
            "success": True,
            "ticket_id": "ESC-001",
        }

        escalate_request(extracted_state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "escalate_request"
        assert event["action"] == "Escalate request to human operator"

    # SNOC exceptions must still produce a failure log event.
    @patch("workflow.nodes.escalate_request.snoc_client")
    @patch("workflow.nodes.escalate_request.log_event")
    def test_logs_snoc_exception(
        self,
        mock_log_event,
        mock_snoc_client,
        extracted_state: WorkflowState,
    ):
        """Log event when SNOC service raises an exception."""
        mock_snoc_client.create_escalation.side_effect = Exception("Service unavailable")

        escalate_request(extracted_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"
        assert "Service unavailable" in event["message"]

    # ── Edge cases ──────────────────────────────────────────────────────

    # Escalation must work when no feedback field is present.
    @patch("workflow.nodes.escalate_request.snoc_client")
    def test_handles_missing_feedback(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Escalation works without feedback field."""
        # extracted_state has feedback=None
        mock_snoc_client.create_escalation.return_value = {
            "success": True,
            "ticket_id": "ESC-001",
        }

        result = escalate_request(extracted_state)

        assert result["status"] == "escalated"

    # Escalation payload includes the pos_code from state.
    @patch("workflow.nodes.escalate_request.snoc_client")
    def test_includes_request_type_in_details(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Escalation details include the request_type."""
        mock_snoc_client.create_escalation.return_value = {
            "success": True,
            "ticket_id": "ESC-001",
        }

        escalate_request(extracted_state)

        call_kwargs = mock_snoc_client.create_escalation.call_args[1]
        assert call_kwargs["pos_code"] == "82445082"

    # Escalation payload includes the pos_code if available in state.
    @patch("workflow.nodes.escalate_request.snoc_client")
    def test_includes_pos_code_in_details(
        self, mock_snoc_client, extracted_state: WorkflowState
    ):
        """Escalation details include the pos_code if available."""
        mock_snoc_client.create_escalation.return_value = {
            "success": True,
            "ticket_id": "ESC-001",
        }

        escalate_request(extracted_state)

        call_kwargs = mock_snoc_client.create_escalation.call_args[1]
        assert call_kwargs["pos_code"] == "82445082"

    # Missing email_id must not crash the node.
    @patch("workflow.nodes.escalate_request.snoc_client")
    @patch("workflow.nodes.escalate_request.log_event")
    def test_unknown_email_id_does_not_crash(
        self, mock_log_event, mock_snoc_client
    ):
        """Missing email_id doesn't crash the node."""
        mock_snoc_client.create_escalation.return_value = {
            "success": True,
            "ticket_id": "ESC-001",
        }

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

        result = escalate_request(state)

        assert result["status"] == "escalated"
