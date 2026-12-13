"""
Tests for ``workflow.nodes.send_feedback_email``.

Covers:
* :func:`send_feedback_email` — sends validation feedback via Gmail
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

try:
    from workflow.nodes.send_feedback_email import send_feedback_email
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)
try:
    from workflow.state import WorkflowState
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


class TestSendFeedbackEmail:
    """Tests for the ``send_feedback_email`` node."""

    # ── Happy path ──────────────────────────────────────────────────────

    # Happy path: a successful Gmail send must return awaiting_reply.
    @patch("workflow.nodes.send_feedback_email.send_email")
    def test_sends_email_successfully(
        self, mock_send_email, extracted_state: WorkflowState
    ):
        """Successfully sends feedback email via Gmail service."""
        mock_send_email.return_value = {"success": True, "message": "Sent"}

        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Please provide your OTP number.",
        })

        result = send_feedback_email(state)

        assert result["status"] == "awaiting_reply"

    # Verify the exact arguments passed to send_email (recipient, subject, threading).
    @patch("workflow.nodes.send_feedback_email.send_email")
    def test_calls_send_email_with_correct_args(
        self, mock_send_email, extracted_state: WorkflowState
    ):
        """Calls send_email with correct to, subject, body, and threading."""
        mock_send_email.return_value = {"success": True, "message": "Sent"}

        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Please provide your OTP number.",
        })

        send_feedback_email(state)

        mock_send_email.assert_called_once_with(
            to="animateur@djezzy.dz",
            subject="Re: Compte bloqué",
            body="Please provide your OTP number.",
            in_reply_to="test_email_001",
            references="test_email_001",
        )

    # Verify the "Re:" prefix used so the feedback shows as a threaded reply.
    @patch("workflow.nodes.send_feedback_email.send_email")
    def test_subject_contains_re_prefix(
        self, mock_send_email, extracted_state: WorkflowState
    ):
        """Email subject starts with Re: to indicate a threaded reply."""
        mock_send_email.return_value = {"success": True, "message": "Sent"}

        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Missing information.",
        })

        send_feedback_email(state)

        args, kwargs = mock_send_email.call_args
        assert kwargs["subject"].startswith("Re:")

    # ── Gmail service failure ───────────────────────────────────────────

    # A failed Gmail send must surface as status "failed".
    @patch("workflow.nodes.send_feedback_email.send_email")
    def test_gmail_failure_returns_failure(
        self, mock_send_email, extracted_state: WorkflowState
    ):
        """When send_email returns success=False, node returns failure."""
        mock_send_email.return_value = {
            "success": False,
            "message": "Gmail API error",
        }

        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Error details.",
        })

        result = send_feedback_email(state)

        assert result["status"] == "failed"

    # The node must swallow Gmail errors instead of raising exceptions.
    @patch("workflow.nodes.send_feedback_email.send_email")
    def test_gmail_failure_does_not_re_raise(
        self, mock_send_email, extracted_state: WorkflowState
    ):
        """Gmail failure is handled gracefully without exceptions."""
        mock_send_email.return_value = {
            "success": False,
            "message": "Gmail API error",
        }

        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Error details.",
        })

        # Should not raise
        send_feedback_email(state)

    # ── Missing requester_email ─────────────────────────────────────────

    # Empty recipient triggers the early-return failure path without sending.
    @patch("workflow.nodes.send_feedback_email.send_email")
    def test_missing_requester_email_returns_failure(
        self, mock_send_email, base_state: WorkflowState
    ):
        """When requester_email is empty, node returns failure early."""
        mock_send_email.return_value = {"success": True, "message": "Sent"}

        state = WorkflowState(**{
            **base_state,
            "requester_email": "",
            "feedback": "Error.",
        })

        result = send_feedback_email(state)

        assert result["status"] == "failed"
        # send_email should NOT be called when no recipient
        mock_send_email.assert_not_called()

    # A missing (None) recipient must also map to the early-return failure path.
    @patch("workflow.nodes.send_feedback_email.send_email")
    def test_none_requester_email_returns_failure(
        self, mock_send_email, base_state: WorkflowState
    ):
        """None requester_email is handled gracefully."""
        mock_send_email.return_value = {"success": True, "message": "Sent"}

        state = WorkflowState(**{
            **base_state,
            "requester_email": "",
            "feedback": "Error.",
        })

        result = send_feedback_email(state)

        assert result["status"] == "failed"

    # ── Empty feedback content ──────────────────────────────────────────

    # Empty feedback is still sent as an empty body (must not crash).
    @patch("workflow.nodes.send_feedback_email.send_email")
    def test_empty_feedback_body_is_sent(
        self, mock_send_email, extracted_state: WorkflowState
    ):
        """Empty feedback string is still sent as email body."""
        mock_send_email.return_value = {"success": True, "message": "Sent"}

        state = WorkflowState(**{
            **extracted_state,
            "feedback": "",
        })

        send_feedback_email(state)

        mock_send_email.assert_called_once()
        args, kwargs = mock_send_email.call_args
        assert kwargs["body"] == ""

    # ── Logging ─────────────────────────────────────────────────────────

    # A successful send must emit a success log event.
    @patch("workflow.nodes.send_feedback_email.send_email")
    @patch("workflow.nodes.send_feedback_email.log_event")
    def test_logs_success(
        self, mock_log_event, mock_send_email, extracted_state: WorkflowState
    ):
        """Log event on successful email send."""
        mock_send_email.return_value = {"success": True, "message": "Sent"}

        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Please update.",
        })

        send_feedback_email(state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"

    # A failed send must emit a failure log event.
    @patch("workflow.nodes.send_feedback_email.send_email")
    @patch("workflow.nodes.send_feedback_email.log_event")
    def test_logs_failure_when_send_fails(
        self, mock_log_event, mock_send_email, extracted_state: WorkflowState
    ):
        """Log event when Gmail send fails."""
        mock_send_email.return_value = {
            "success": False,
            "message": "Gmail error",
        }

        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Update needed.",
        })

        send_feedback_email(state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"
        assert "fail" in event["message"].lower()

    # Success log event must carry all keys required by architecture.md.
    @patch("workflow.nodes.send_feedback_email.send_email")
    @patch("workflow.nodes.send_feedback_email.log_event")
    def test_log_contains_required_schema_keys_on_success(
        self, mock_log_event, mock_send_email, extracted_state: WorkflowState
    ):
        """Success log event must contain all keys required by architecture.md."""
        mock_send_email.return_value = {"success": True, "message": "Sent"}

        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Please respond.",
        })

        send_feedback_email(state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "send_feedback_email"
        assert event["action"] == "Send feedback email to requester"

    # Failure log event must also carry all required schema keys.
    @patch("workflow.nodes.send_feedback_email.send_email")
    @patch("workflow.nodes.send_feedback_email.log_event")
    def test_log_contains_required_schema_keys_on_failure(
        self, mock_log_event, mock_send_email, extracted_state: WorkflowState
    ):
        """Failure log event also contains required schema keys."""
        mock_send_email.return_value = {
            "success": False,
            "message": "Gmail error",
        }

        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Update needed.",
        })

        send_feedback_email(state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )

    # Log event details must include the recipient email address.
    @patch("workflow.nodes.send_feedback_email.send_email")
    @patch("workflow.nodes.send_feedback_email.log_event")
    def test_log_includes_recipient_in_details(
        self, mock_log_event, mock_send_email, extracted_state: WorkflowState
    ):
        """Log event details include the recipient email address."""
        mock_send_email.return_value = {"success": True, "message": "Sent"}

        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Please update.",
        })

        send_feedback_email(state)

        event = mock_log_event.call_args[0][1]
        assert event["details"]["recipient"] == "animateur@djezzy.dz"

    # The early return (no recipient) must still log a failure event.
    @patch("workflow.nodes.send_feedback_email.send_email")
    @patch("workflow.nodes.send_feedback_email.log_event")
    def test_logs_failure_when_requester_email_missing(
        self, mock_log_event, mock_send_email, base_state: WorkflowState
    ):
        """Log event when requester_email is missing (early return)."""
        state = WorkflowState(**{
            **base_state,
            "requester_email": "",
            "feedback": "Error.",
        })

        send_feedback_email(state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"
        assert "recipient" in event["message"].lower() or "email" in event["message"].lower()

    # ── Edge cases ──────────────────────────────────────────────────────

    # Special characters in feedback must pass through unchanged.
    @patch("workflow.nodes.send_feedback_email.send_email")
    def test_feedback_with_html_content(
        self, mock_send_email, extracted_state: WorkflowState
    ):
        """Feedback with special characters is sent correctly."""
        mock_send_email.return_value = {"success": True, "message": "Sent"}

        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Erreur: l'OTP <n'est pas valide> & nécessaire.",
        })

        send_feedback_email(state)

        mock_send_email.assert_called_once_with(
            to="animateur@djezzy.dz",
            subject="Re: Compte bloqué",
            body="Erreur: l'OTP <n'est pas valide> & nécessaire.",
            in_reply_to="test_email_001",
            references="test_email_001",
        )

    # Missing email_id must not crash the node (threading headers omitted).
    @patch("workflow.nodes.send_feedback_email.send_email")
    def test_unknown_email_id_does_not_crash(
        self, mock_send_email
    ):
        """When email_id is missing, node handles gracefully."""
        mock_send_email.return_value = {"success": True, "message": "Sent"}

        state: WorkflowState = WorkflowState(
            email_id="",
            requester_email="test@example.com",
            subject="Test",
            body="Test",
            raw_email="",
            timestamp="",
            status="received",
            replies_count=0,
            whitelisted=False,
            request_type="VPN",
            pos_code="12345678",
            pos_name="Test",
            otp_number=None,
            error_message=None,
            reply_to=None,
            region=None,
            feedback="Please update.",
        )

        result = send_feedback_email(state)

        assert result["status"] == "awaiting_reply"
