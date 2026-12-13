"""
Tests for ``workflow.nodes.check_reply``.

Covers:
* :func:`check_reply` — the LangGraph node
* :func:`route_after_check_reply` — the conditional edge router
"""

from __future__ import annotations

from unittest.mock import ANY, patch

import pytest

from workflow.nodes.check_reply import (
    check_reply,
    route_after_check_reply,
)
from workflow.state import WorkflowState


# ============================================================================
# check_reply (node function)
# ============================================================================


class TestCheckReply:
    """Tests for the ``check_reply`` node."""

    def test_returns_reply_to_field(self, base_state: WorkflowState):
        """The node always returns a dict with ``reply_to``."""
        result = check_reply(base_state)
        assert isinstance(result, dict)
        assert "reply_to" in result

    def test_new_request_when_reply_to_is_none(
        self, base_state: WorkflowState
    ):
        """When ``reply_to`` is None, the email is identified as new request."""
        result = check_reply(base_state)
        assert result["reply_to"] is None

    def test_new_request_when_reply_to_is_empty_string(
        self, base_state: WorkflowState
    ):
        """When ``reply_to`` is an empty string, treat as new request."""
        state = WorkflowState(**{**base_state, "reply_to": ""})
        result = check_reply(state)
        assert result["reply_to"] == ""

    def test_reply_when_reply_to_is_populated(
        self, reply_state: WorkflowState
    ):
        """When ``reply_to`` is set, the email is identified as a reply."""
        result = check_reply(reply_state)
        assert result["reply_to"] == "parent_email_001"

    @patch("workflow.nodes.check_reply.log_event")
    def test_logs_new_request_outcome(
        self, mock_log_event, base_state: WorkflowState
    ):
        """Log event should indicate 'new request' when reply_to is None."""
        check_reply(base_state)

        mock_log_event.assert_called_once()
        call_kwargs = mock_log_event.call_args[0][1]
        assert call_kwargs["status"] == "success"
        assert call_kwargs["details"]["outcome"] == "new_request"

    @patch("workflow.nodes.check_reply.log_event")
    def test_logs_reply_outcome(
        self, mock_log_event, reply_state: WorkflowState
    ):
        """Log event should indicate 'reply' when reply_to is populated."""
        check_reply(reply_state)

        mock_log_event.assert_called_once()
        call_kwargs = mock_log_event.call_args[0][1]
        assert call_kwargs["details"]["outcome"] == "reply"
        assert call_kwargs["details"]["reply_to"] == "parent_email_001"

    @patch("workflow.nodes.check_reply.log_event")
    def test_log_contains_required_schema_keys(
        self, mock_log_event, base_state: WorkflowState
    ):
        """Log event must contain all keys required by architecture.md."""
        check_reply(base_state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "check_reply"
        assert event["action"] == "Determine if email is new request or reply"

    def test_unknown_email_id_handled(self):
        """Gracefully handle missing email_id."""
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
        # Should not raise
        result = check_reply(state)
        assert result["reply_to"] is None


# ============================================================================
# route_after_check_reply (conditional edge router)
# ============================================================================


class TestRouteAfterCheckReply:
    """Tests for the ``route_after_check_reply`` conditional edge router."""

    def test_returns_new_request_when_reply_to_is_none(
        self, base_state: WorkflowState
    ):
        # base_state has reply_to=None, so the router must send a new request.
        assert route_after_check_reply(base_state) == "new_request"

    def test_returns_new_request_when_reply_to_is_empty(self):
        state: WorkflowState = WorkflowState(
            email_id="t",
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
            reply_to="",  # empty string
            region=None,
            feedback=None,
        )
        assert route_after_check_reply(state) == "new_request"

    def test_returns_reply_when_reply_to_is_populated(
        self, reply_state: WorkflowState
    ):
        # reply_state carries reply_to="parent_email_001" → routed as reply.
        assert route_after_check_reply(reply_state) == "reply"

    def test_returns_reply_when_reply_to_has_whitespace(self):
        """Whitespace-only reply_to should still be treated as reply."""
        state: WorkflowState = WorkflowState(
            email_id="t",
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
            reply_to="  non-empty  ",
            region=None,
            feedback=None,
        )
        assert route_after_check_reply(state) == "reply"

    def test_return_type_is_literal_string(self, base_state: WorkflowState):
        """Router returns one of the expected Literal values."""
        result = route_after_check_reply(base_state)
        assert result in ("new_request", "reply")
