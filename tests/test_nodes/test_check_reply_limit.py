"""
Tests for ``workflow.nodes.check_reply_limit``.

Covers:
* :func:`check_reply_limit` — the LangGraph node (increments count, persists)
* :func:`route_after_reply_limit` — the conditional edge router
"""

from __future__ import annotations

from unittest.mock import ANY, patch

import pytest

# The real module constant is imported so router tests use the live limit.
from workflow.nodes.check_reply_limit import (
    _REPLY_LIMIT,
    check_reply_limit,
    route_after_reply_limit,
)
from workflow.state import WorkflowState


# ============================================================================
# check_reply_limit (node function)
# ============================================================================


class TestCheckReplyLimit:
    """Tests for the ``check_reply_limit`` node."""

    # ── Happy path ──────────────────────────────────────────────────────

    @patch("workflow.nodes.check_reply_limit.update_reply")
    def test_increments_reply_count(
        self, mock_update_reply, base_state: WorkflowState
    ):
        """Starting from 0, replies_count becomes 1."""
        result = check_reply_limit(base_state)
        assert result["replies_count"] == 1

    @patch("workflow.nodes.check_reply_limit.update_reply")
    def test_increments_from_existing_count(
        self, mock_update_reply, base_state: WorkflowState
    ):
        """If state already has replies_count=2, it becomes 3."""
        state = WorkflowState(**{**base_state, "replies_count": 2})
        result = check_reply_limit(state)
        assert result["replies_count"] == 3

    @patch("workflow.nodes.check_reply_limit.update_reply")
    def test_persists_within_limit_status(
        self, mock_update_reply, base_state: WorkflowState
    ):
        """When still within limit, persists status='processing'."""
        check_reply_limit(base_state)
        mock_update_reply.assert_called_once_with(
            email_id="test_email_001",
            reply_to="",
            replies_count=1,
            status="processing",
        )

    @patch("workflow.nodes.check_reply_limit.update_reply")
    def test_persists_escalated_status_when_limit_exceeded(
        self, mock_update_reply, base_state: WorkflowState
    ):
        """When limit reached (3rd reply: 0→1→2→3), persists escalated."""
        state = WorkflowState(**{**base_state, "replies_count": 2})
        check_reply_limit(state)
        mock_update_reply.assert_called_once_with(
            email_id="test_email_001",
            reply_to="",
            replies_count=3,
            status="escalated",
        )

    @patch("workflow.nodes.check_reply_limit.update_reply")
    def test_passes_reply_to_to_db(
        self, mock_update_reply, reply_state: WorkflowState
    ):
        """When reply_to is set, it's passed to update_reply."""
        check_reply_limit(reply_state)
        mock_update_reply.assert_called_once_with(
            email_id="test_email_001",
            reply_to="parent_email_001",
            replies_count=1,
            status="processing",
        )

    # ── Logging ─────────────────────────────────────────────────────────

    @patch("workflow.nodes.check_reply_limit.update_reply")
    @patch("workflow.nodes.check_reply_limit.log_event")
    def test_logs_within_limit(
        self, mock_log_event, mock_update_reply, base_state: WorkflowState
    ):
        """Log event indicates being within limit."""
        check_reply_limit(base_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert event["details"]["within_limit"] is True
        assert event["details"]["replies_count"] == 1

    @patch("workflow.nodes.check_reply_limit.update_reply")
    @patch("workflow.nodes.check_reply_limit.log_event")
    def test_logs_limit_exceeded(
        self, mock_log_event, mock_update_reply, base_state: WorkflowState
    ):
        """Log event indicates limit was exceeded."""
        state = WorkflowState(**{**base_state, "replies_count": 2})
        check_reply_limit(state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["details"]["within_limit"] is False
        assert event["details"]["replies_count"] == 3
        assert "escalating" in event["message"].lower()

    @patch("workflow.nodes.check_reply_limit.update_reply")
    @patch("workflow.nodes.check_reply_limit.log_event")
    def test_log_contains_required_schema_keys(
        self, mock_log_event, mock_update_reply, base_state: WorkflowState
    ):
        """Log event must contain all keys required by architecture.md."""
        check_reply_limit(base_state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "check_reply_limit"
        assert event["action"] == "Verify reply count limit"

    # ── Edge cases ──────────────────────────────────────────────────────

    @patch("workflow.nodes.check_reply_limit.update_reply")
    def test_handles_missing_reply_to(
        self, mock_update_reply, base_state: WorkflowState
    ):
        """When reply_to is None, passes empty string to update_reply."""
        check_reply_limit(base_state)
        args, kwargs = mock_update_reply.call_args
        assert kwargs["reply_to"] == ""

    @patch("workflow.nodes.check_reply_limit.update_reply")
    def test_handles_unknown_email_id(
        self, mock_update_reply
    ):
        """When email_id is missing/empty, doesn't crash."""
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
        result = check_reply_limit(state)
        assert result["replies_count"] == 1


# ============================================================================
# route_after_reply_limit (conditional edge router)
# ============================================================================


class TestRouteAfterReplyLimit:
    """Tests for the ``route_after_reply_limit`` conditional edge router."""

    def test_returns_ok_when_count_below_limit(self):
        """replies_count < REPLY_LIMIT → 'ok'."""
        state: WorkflowState = _state_with_count(0)
        assert route_after_reply_limit(state) == "ok"

        state = _state_with_count(1)
        assert route_after_reply_limit(state) == "ok"

        state = _state_with_count(2)
        assert route_after_reply_limit(state) == "ok"

    def test_returns_exceeded_when_count_at_limit(self):
        """replies_count == REPLY_LIMIT → 'exceeded'."""
        state = _state_with_count(_REPLY_LIMIT)
        assert route_after_reply_limit(state) == "exceeded"

    def test_returns_exceeded_when_count_above_limit(self):
        """replies_count > REPLY_LIMIT → 'exceeded'."""
        state = _state_with_count(10)
        assert route_after_reply_limit(state) == "exceeded"

    def test_handles_missing_replies_count(self):
        """When replies_count is missing, defaults to 0 → 'ok'."""
        state = _state_with_count(0)
        del state["replies_count"]  # type: ignore[misc]
        # int(state.get("replies_count", 0)) → 0, 0 < 3 → 'ok'
        result = route_after_reply_limit(state)
        assert result == "ok"

    def test_return_type_is_literal_string(self):
        """Router returns one of the expected Literal values."""
        state = _state_with_count(0)
        assert route_after_reply_limit(state) in ("ok", "exceeded")

        state = _state_with_count(10)
        assert route_after_reply_limit(state) in ("ok", "exceeded")


# ============================================================================
# Helpers
# ============================================================================


def _state_with_count(count: int) -> WorkflowState:
    """Build a minimal WorkflowState with the given replies_count."""
    return WorkflowState(
        email_id="t",
        requester_email="",
        subject="",
        body="",
        raw_email="",
        timestamp="",
        status="received",
        replies_count=count,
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
