"""
Tests for ``workflow.nodes.resolve_parent_email``.

Covers:
* :func:`resolve_parent_email` — looks up the parent email in the DB
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from workflow.nodes.resolve_parent_email import resolve_parent_email
from workflow.state import WorkflowState


class TestResolveParentEmail:
    """Tests for the ``resolve_parent_email`` node."""

    # ── Happy path ──────────────────────────────────────────────────────

    @patch("workflow.nodes.resolve_parent_email.fetch_email")
    def test_parent_found(
        self, mock_fetch_email, reply_state: WorkflowState
    ):
        """When parent exists in DB, returns resolved=True."""
        mock_fetch_email.return_value = {
            "email_id": "parent_email_001",
            "subject": "Original request",
            "requester_email": "animateur@djezzy.dz",
        }

        result = resolve_parent_email(reply_state)

        assert result["parent_resolved"] is True
        assert result["parent_email_id"] == "parent_email_001"

    @patch("workflow.nodes.resolve_parent_email.fetch_email")
    def test_queries_db_with_reply_to(
        self, mock_fetch_email, reply_state: WorkflowState
    ):
        """fetch_email is called with the reply_to value."""
        mock_fetch_email.return_value = {
            "email_id": "parent_email_001",
        }

        resolve_parent_email(reply_state)
        mock_fetch_email.assert_called_once_with("parent_email_001")

    # ── Error paths ─────────────────────────────────────────────────────

    @patch("workflow.nodes.resolve_parent_email.fetch_email")
    def test_parent_not_found(
        self, mock_fetch_email, reply_state: WorkflowState
    ):
        """When fetch_email returns None, returns resolved=False."""
        mock_fetch_email.return_value = None

        result = resolve_parent_email(reply_state)

        # Even on failure, parent_email_id echoes the reply_to reference.
        assert result["parent_resolved"] is False
        assert result["parent_email_id"] == "parent_email_001"

    def test_no_reply_to(self, base_state: WorkflowState):
        """When reply_to is None, returns resolved=False early."""
        result = resolve_parent_email(base_state)

        assert result["parent_resolved"] is False
        assert result["parent_email_id"] is None

    def test_empty_reply_to(self, base_state: WorkflowState):
        """When reply_to is empty string, returns resolved=False early."""
        state = WorkflowState(**{**base_state, "reply_to": ""})
        result = resolve_parent_email(state)

        assert result["parent_resolved"] is False
        assert result["parent_email_id"] is None

    # ── Logging ─────────────────────────────────────────────────────────

    @patch("workflow.nodes.resolve_parent_email.fetch_email")
    @patch("workflow.nodes.resolve_parent_email.log_event")
    def test_logs_success(
        self, mock_log_event, mock_fetch_email, reply_state: WorkflowState
    ):
        """Log event on successful parent resolution."""
        mock_fetch_email.return_value = {
            "email_id": "parent_email_001",
            "subject": "Original request",
        }

        resolve_parent_email(reply_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert event["details"]["reply_to"] == "parent_email_001"

    @patch("workflow.nodes.resolve_parent_email.log_event")
    def test_logs_failure_no_reply_to(
        self, mock_log_event, base_state: WorkflowState
    ):
        """Log event when reply_to is missing."""
        resolve_parent_email(base_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"
        assert "No reply_to" in event["message"]

    @patch("workflow.nodes.resolve_parent_email.fetch_email")
    @patch("workflow.nodes.resolve_parent_email.log_event")
    def test_logs_failure_parent_not_found(
        self, mock_log_event, mock_fetch_email, reply_state: WorkflowState
    ):
        """Log event when parent email doesn't exist."""
        mock_fetch_email.return_value = None

        resolve_parent_email(reply_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"
        assert "not found" in event["message"].lower()

    # ── Edge cases ──────────────────────────────────────────────────────

    @patch("workflow.nodes.resolve_parent_email.fetch_email")
    def test_unknown_email_id_handled(
        self, mock_fetch_email
    ):
        """Missing email_id doesn't crash."""
        mock_fetch_email.return_value = None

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
            reply_to="parent_001",
            region=None,
            feedback=None,
        )
        result = resolve_parent_email(state)
        # Should still process, email_id is just for logging
        assert result["parent_resolved"] is not None
