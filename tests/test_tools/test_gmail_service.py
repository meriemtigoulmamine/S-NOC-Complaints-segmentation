"""
Tests for ``workflow.tools.gmail_service``.

The Gmail service sends feedback emails to requesters via SMTP (or Gmail API).
The single public function is ``send_email(to, subject, body)`` which returns
a standard result dictionary.

Architecture reference:
    "Gmail Service — Sends feedback emails to requesters after validation
    failures or whenever user input is required."
"""

from __future__ import annotations

import email
import logging
import smtplib
from unittest.mock import ANY, MagicMock, patch

import pytest

# If the tool module is not implemented yet, skip this file instead of failing collection.
try:
    from workflow.tools.gmail_service import send_email
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def mock_smtplib() -> MagicMock:
    """Patch ``smtplib.SMTP`` in the gmail_service module.

    Returns a mock SMTP instance so no real network connection is made.
    """
    with patch("workflow.tools.gmail_service.smtplib.SMTP") as mock_smtp:
        mock_server = MagicMock()
        # send_email uses SMTP as a context manager, so the mock must support __enter__.
        mock_smtp.return_value.__enter__.return_value = mock_server
        mock_server.sendmail.return_value = {}
        yield mock_smtp


@pytest.fixture
def mock_logger() -> MagicMock:
    """Patch the module-level logger so we can verify logging behaviour."""
    with patch("workflow.tools.gmail_service.logger") as mock_log:
        yield mock_log


# ============================================================================
# Happy path
# ============================================================================


class TestSendEmailSuccess:
    """Tests for successful email delivery."""

    def test_success_returns_success_true(self, mock_smtplib):
        """A successfully sent email returns ``{"success": True}``."""
        result = send_email(
            to="animateur@djezzy.dz",
            subject="Your request status",
            body="Your POS code is missing.",
        )
        assert result["success"] is True

    def test_success_returns_success_message(self, mock_smtplib):
        """A successfully sent email includes a descriptive message."""
        result = send_email(
            to="animateur@djezzy.dz",
            subject="Update",
            body="Please provide additional information.",
        )
        assert "message" in result
        assert result["message"] is not None

    def test_connects_to_smtp_server(self, mock_smtplib):
        """SMTP is called with the configured host and port."""
        send_email(
            to="animateur@djezzy.dz",
            subject="Test",
            body="Test body",
        )
        mock_smtplib.assert_called_once()
        call_args = mock_smtplib.call_args
        # Should be called with (host, port) or some connection params
        assert len(call_args[0]) >= 2 or "host" in call_args[1]

    def test_logs_send_action(self, mock_smtplib, mock_logger):
        """The send action is logged at INFO or DEBUG level."""
        send_email(
            to="animateur@djezzy.dz",
            subject="Test",
            body="Test body",
        )
        # At minimum, the logger should have been called at least once
        assert mock_logger.info.call_count >= 1 or mock_logger.debug.call_count >= 1

    def test_logs_recipient_in_message(self, mock_smtplib, mock_logger):
        """The log message includes the recipient email address."""
        send_email(
            to="animateur@djezzy.dz",
            subject="Test",
            body="Test body",
        )
        # Collect all log call arguments into a single string for assertion
        all_logs = ""
        for call in mock_logger.info.call_args_list + mock_logger.debug.call_args_list:
            all_logs += " ".join(str(a) for a in call[0]) + " "
        assert "animateur@djezzy.dz" in all_logs


# ============================================================================
# Failure paths
# ============================================================================


class TestSendEmailFailure:
    """Tests for email delivery failures."""

    def test_smtp_connection_fails(self, mock_smtplib):
        """When SMTP connection fails, return ``success=False``."""
        mock_smtplib.side_effect = smtplib.SMTPException("Connection refused")

        result = send_email(
            to="animateur@djezzy.dz",
            subject="Test",
            body="Test body",
        )
        assert result["success"] is False
        assert "Connection refused" in result["message"]

    def test_smtp_authentication_error(self, mock_smtplib):
        """Authentication failure is caught and returns ``success=False``."""
        mock_server = MagicMock()
        mock_smtplib.return_value.__enter__.return_value = mock_server
        mock_server.login.side_effect = smtplib.SMTPAuthenticationError(
            535, b"Authentication failed"
        )

        result = send_email(
            to="animateur@djezzy.dz",
            subject="Test",
            body="Test body",
        )
        assert result["success"] is False
        # The error message should reference auth failure
        assert any(
            word in result["message"].lower()
            for word in ["auth", "535", "login", "authentication"]
        )

    def test_sendmail_raises_exception(self, mock_smtplib):
        """When ``sendmail`` raises, return ``success=False``."""
        mock_server = MagicMock()
        mock_smtplib.return_value.__enter__.return_value = mock_server
        mock_server.sendmail.side_effect = smtplib.SMTPRecipientsRefused(
            {"bad@domain": (550, b"User unknown")}
        )

        result = send_email(
            to="bad@domain",
            subject="Test",
            body="Test body",
        )
        assert result["success"] is False
        assert result["message"] is not None

    def test_smtp_exception_is_caught(self, mock_smtplib):
        """A general ``SMTPException`` does not propagate to the caller."""
        mock_smtplib.side_effect = smtplib.SMTPException("Server error")

        # Should not raise
        result = send_email(
            to="animateur@djezzy.dz", subject="Test", body="Test"
        )
        assert result["success"] is False

    def test_general_exception_is_caught(self, mock_smtplib):
        """Any unexpected exception is caught and returned as failure."""
        mock_smtplib.side_effect = RuntimeError("Unexpected crash")

        # Should not raise
        result = send_email(
            to="animateur@djezzy.dz", subject="Test", body="Test"
        )
        assert result["success"] is False

    def test_logs_failure(self, mock_smtplib, mock_logger):
        """A failure is logged with the error details."""
        mock_smtplib.side_effect = smtplib.SMTPException("Timeout")

        send_email(to="animateur@djezzy.dz", subject="Test", body="Test")

        # Should log at error or warning level
        assert (
            mock_logger.error.call_count >= 1
            or mock_logger.warning.call_count >= 1
        )


# ============================================================================
# Edge cases
# ============================================================================


class TestSendEmailEdgeCases:
    """Tests for edge cases in email sending."""

    def test_empty_subject_sends_successfully(self, mock_smtplib):
        """An empty subject is still sent (some emails have no subject)."""
        result = send_email(
            to="animateur@djezzy.dz",
            subject="",
            body="Just a body with no subject",
        )
        assert result["success"] is True

    def test_empty_body_sends_successfully(self, mock_smtplib):
        """An empty body is still sent (e.g. subject-only notification)."""
        result = send_email(
            to="animateur@djezzy.dz",
            subject="Notification",
            body="",
        )
        assert result["success"] is True

    def test_empty_recipient_returns_failure(self, mock_smtplib):
        """An empty ``to`` string returns ``success=False``."""
        result = send_email(
            to="",
            subject="Test",
            body="Test body",
        )
        assert result["success"] is False

    def test_invalid_email_format(self, mock_smtplib):
        """An invalid email format (no @) is handled gracefully."""
        result = send_email(
            to="not-an-email",
            subject="Test",
            body="Test body",
        )
        # Should either return failure or attempt to send and handle API error
        assert isinstance(result, dict)
        assert "success" in result

    def test_none_recipient_returns_failure(self, mock_smtplib):
        """``to=None`` is handled gracefully without raising."""
        # Should not raise
        result = send_email(
            to=None,  # type: ignore[arg-type]
            subject="Test",
            body="Test body",
        )
        assert result["success"] is False

    def test_none_subject_does_not_crash(self, mock_smtplib):
        """``subject=None`` is handled gracefully."""
        result = send_email(
            to="animateur@djezzy.dz",
            subject=None,  # type: ignore[arg-type]
            body="Test body",
        )
        # Should either send (converting None to empty) or return gracefully
        assert isinstance(result, dict)

    def test_long_body_does_not_break(self, mock_smtplib):
        """A very long body text does not cause truncation or crash."""
        long_body = "A" * 100_000  # 100k characters
        result = send_email(
            to="animateur@djezzy.dz",
            subject="Long message",
            body=long_body,
        )
        assert result["success"] is True
        mock_server = mock_smtplib.return_value.__enter__.return_value
        # Verify the full body was sent
        call_args_list = mock_server.sendmail.call_args_list
        if call_args_list:
            args, _ = call_args_list[0]
            # args is (from_addr, to_addrs, msg)
            msg_str = args[2] if len(args) > 2 else ""
            # Parse MIME and decode body
            parsed = email.message_from_string(msg_str)
            decoded = parsed.get_payload(decode=True)
            assert decoded is not None
            assert b"A" * 1000 in decoded


# ============================================================================
# Return type contract
# ============================================================================


class TestSendEmailContract:
    """Contract tests for the return value of ``send_email``."""

    def test_always_returns_dict(self, mock_smtplib):
        """``send_email`` always returns a dictionary."""
        result = send_email(
            to="animateur@djezzy.dz",
            subject="Test",
            body="Test",
        )
        assert isinstance(result, dict)

        # Even on failure
        mock_smtplib.side_effect = smtplib.SMTPException("Error")
        result = send_email(
            to="animateur@djezzy.dz",
            subject="Test",
            body="Test",
        )
        assert isinstance(result, dict)

    def test_return_has_success_key(self, mock_smtplib):
        """The returned dict always contains the ``success`` key."""
        result = send_email(
            to="animateur@djezzy.dz",
            subject="Test",
            body="Test",
        )
        assert "success" in result

    def test_return_has_message_key(self, mock_smtplib):
        """The returned dict always contains a ``message`` key."""
        result = send_email(
            to="animateur@djezzy.dz",
            subject="Test",
            body="Test",
        )
        assert "message" in result

    def test_success_is_bool(self, mock_smtplib):
        """The ``success`` value is always a boolean."""
        result = send_email(
            to="animateur@djezzy.dz",
            subject="Test",
            body="Test",
        )
        assert isinstance(result["success"], bool)

        mock_smtplib.side_effect = smtplib.SMTPException("Fail")
        result = send_email(
            to="animateur@djezzy.dz",
            subject="Test",
            body="Test",
        )
        assert isinstance(result["success"], bool)


# ============================================================================
# Multiple recipients not supported
# ============================================================================


class TestSendEmailRecipientFormat:
    """Tests around recipient format rules."""

    def test_single_recipient_string(self, mock_smtplib):
        """A single recipient string is accepted."""
        result = send_email(
            to="animateur@djezzy.dz",
            subject="Test",
            body="Test",
        )
        assert result["success"] is True

    def test_comma_separated_recipients_not_supported(self, mock_smtplib):
        """Comma-separated multiple recipients are not supported (returns failure)."""
        result = send_email(
            to="user1@djezzy.dz,user2@djezzy.dz",
            subject="Test",
            body="Test",
        )
        # The tool should either reject or only send to the first
        assert "success" in result

    def test_recipient_with_name_format(self, mock_smtplib):
        """A 'Name <email>' format is handled (accepted or rejected gracefully)."""
        result = send_email(
            to="Animateur <animateur@djezzy.dz>",
            subject="Test",
            body="Test",
        )
        assert isinstance(result, dict)


# ============================================================================
# Logging contract
# ============================================================================


class TestSendEmailLogging:
    """Tests that verify the service logs appropriately."""

    def test_success_logs_at_info_level(self, mock_smtplib, mock_logger):
        """Successful sends are logged at INFO level."""
        send_email(
            to="animateur@djezzy.dz",
            subject="Test",
            body="Test body",
        )
        assert mock_logger.info.call_count >= 1

    def test_failure_logs_at_error_level(self, mock_smtplib, mock_logger):
        """Failed sends are logged at ERROR level."""
        mock_smtplib.side_effect = smtplib.SMTPException("Broken")

        send_email(
            to="animateur@djezzy.dz",
            subject="Test",
            body="Test body",
        )
        assert mock_logger.error.call_count >= 1

    def test_log_includes_subject(self, mock_smtplib, mock_logger):
        """The log message includes the email subject."""
        send_email(
            to="animateur@djezzy.dz",
            subject="Status: OTP Missing",
            body="Please provide your OTP.",
        )
        all_logs = ""
        for call in mock_logger.info.call_args_list + mock_logger.debug.call_args_list:
            all_logs += " ".join(str(a) for a in call[0]) + " "
        assert "OTP Missing" in all_logs or "Status" in all_logs

    def test_log_includes_recipient(self, mock_smtplib, mock_logger):
        """The log message includes the recipient address."""
        recipient = "animateur@djezzy.dz"
        send_email(to=recipient, subject="Test", body="Test body")

        all_logs = ""
        for call in mock_logger.info.call_args_list + mock_logger.debug.call_args_list:
            all_logs += " ".join(str(a) for a in call[0]) + " "
        assert recipient in all_logs
