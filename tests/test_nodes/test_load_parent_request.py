"""
Tests for ``workflow.nodes.load_parent_request``.

Covers:
* :func:`load_parent_request` — inherits fields from parent without overwriting
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from workflow.nodes.load_parent_request import load_parent_request
from workflow.state import WorkflowState


class TestLoadParentRequest:
    """Tests for the ``load_parent_request`` node."""

    # ── Happy path ──────────────────────────────────────────────────────

    @patch("workflow.nodes.load_parent_request.fetch_email")
    def test_inherits_missing_fields(
        self, mock_fetch_email, base_state: WorkflowState, parent_email: dict
    ):
        """Inherits fields that are None in current state but set in parent."""
        mock_fetch_email.return_value = parent_email

        state = WorkflowState(**{**base_state, "reply_to": "parent_email_001"})
        result = load_parent_request(state)

        assert result["request_type"] == "Unlock Account"
        assert result["pos_code"] == "82445082"
        assert result["pos_name"] == "Kiosque Al Djazair"
        assert result["region"] == "Alger"

    @patch("workflow.nodes.load_parent_request.fetch_email")
    def test_does_not_overwrite_existing_values(
        self, mock_fetch_email, extracted_state: WorkflowState, parent_email: dict
    ):
        """Fields already populated in current state are NOT overwritten."""
        mock_fetch_email.return_value = parent_email

        # extracted_state has request_type, pos_code, pos_name set, but
        # region is None — region IS in _INHERITED_FIELDS so it WILL be
        # inherited from parent.
        state = WorkflowState(
            **{**extracted_state, "reply_to": "parent_email_001"}
        )
        result = load_parent_request(state)

        # These already exist in extracted_state → NOT inherited
        assert "request_type" not in result
        assert "pos_code" not in result
        assert "pos_name" not in result
        # region is None in extracted_state → inherited from parent
        assert result.get("region") == "Alger"

    @patch("workflow.nodes.load_parent_request.fetch_email")
    def test_skips_fields_where_parent_is_none(
        self, mock_fetch_email, base_state: WorkflowState
    ):
        """Fields that are None in parent are not included in result."""
        mock_fetch_email.return_value = {
            "email_id": "parent_email_001",
            "request_type": None,
            "pos_code": None,
            "pos_name": None,
            "otp_number": None,
            "error_message": None,
            "region": None,
            "replies_count": 0,
        }

        state = WorkflowState(**{**base_state, "reply_to": "parent_email_001"})
        result = load_parent_request(state)

        assert result == {"replies_count": 0}  # nothing inherited except count

    @patch("workflow.nodes.load_parent_request.fetch_email")
    def test_queries_db_with_reply_to(
        self, mock_fetch_email, base_state: WorkflowState, parent_email: dict
    ):
        """fetch_email is called with the reply_to value."""
        mock_fetch_email.return_value = parent_email

        state = WorkflowState(**{**base_state, "reply_to": "parent_email_001"})
        load_parent_request(state)

        mock_fetch_email.assert_called_once_with("parent_email_001")

    # ── Error paths ─────────────────────────────────────────────────────

    def test_no_reply_to_returns_empty(self, base_state: WorkflowState):
        """When reply_to is None, returns empty dict."""
        result = load_parent_request(base_state)
        assert result == {}

    @patch("workflow.nodes.load_parent_request.fetch_email")
    def test_parent_not_found_returns_empty(
        self, mock_fetch_email, base_state: WorkflowState
    ):
        """When fetch_email returns None, returns empty dict."""
        mock_fetch_email.return_value = None

        state = WorkflowState(**{**base_state, "reply_to": "parent_email_001"})
        result = load_parent_request(state)

        assert result == {}

    # ── Logging ─────────────────────────────────────────────────────────

    @patch("workflow.nodes.load_parent_request.fetch_email")
    @patch("workflow.nodes.load_parent_request.log_event")
    def test_logs_success(
        self,
        mock_log_event,
        mock_fetch_email,
        base_state: WorkflowState,
        parent_email: dict,
    ):
        """Log event on successful inheritance."""
        mock_fetch_email.return_value = parent_email

        state = WorkflowState(**{**base_state, "reply_to": "parent_email_001"})
        load_parent_request(state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert event["details"]["reply_to"] == "parent_email_001"
        assert len(event["details"]["inherited_fields"]) > 0

    @patch("workflow.nodes.load_parent_request.fetch_email")
    @patch("workflow.nodes.load_parent_request.log_event")
    def test_logs_success_with_empty_inheritance(
        self,
        mock_log_event,
        mock_fetch_email,
        extracted_state: WorkflowState,
        parent_email: dict,
    ):
        """Log event when all fields already populated (nothing inherited)."""
        mock_fetch_email.return_value = parent_email

        # Set region so it's NOT inherited (extracted has None for region
        # and _INHERITED_FIELDS includes region, so we must set it here)
        state = WorkflowState(
            **{
                **extracted_state,
                "reply_to": "parent_email_001",
                "region": "Alger",  # already populated → not inherited
            }
        )
        load_parent_request(state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert len(event["details"]["inherited_fields"]) == 0

    @patch("workflow.nodes.load_parent_request.log_event")
    def test_logs_failure_no_reply_to(
        self, mock_log_event, base_state: WorkflowState
    ):
        """Log event when reply_to is missing."""
        load_parent_request(base_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"
        assert "No reply_to" in event["message"]

    @patch("workflow.nodes.load_parent_request.fetch_email")
    @patch("workflow.nodes.load_parent_request.log_event")
    def test_logs_failure_parent_not_found(
        self,
        mock_log_event,
        mock_fetch_email,
        base_state: WorkflowState,
    ):
        """Log event when parent doesn't exist."""
        mock_fetch_email.return_value = None

        state = WorkflowState(**{**base_state, "reply_to": "parent_email_001"})
        load_parent_request(state)

        # Both failure logging and empty return
        assert mock_log_event.call_count >= 1
        # The second log call (if any) or check it was called
        last_event = mock_log_event.call_args[0][1]
        assert last_event["status"] == "failure"

    # ── Edge cases ──────────────────────────────────────────────────────

    @patch("workflow.nodes.load_parent_request.fetch_email")
    def test_empty_string_handled_like_none(
        self, mock_fetch_email, base_state: WorkflowState, parent_email: dict
    ):
        """Empty string in current state is treated same as None (overwritable)."""
        mock_fetch_email.return_value = parent_email

        state = WorkflowState(
            **{
                **base_state,
                "reply_to": "parent_email_001",
                "pos_code": "",  # empty string, should be overwritten
            }
        )
        result = load_parent_request(state)

        assert result["pos_code"] == "82445082"  # inherited

    @patch("workflow.nodes.load_parent_request.fetch_email")
    def test_unknown_email_id_does_not_crash(
        self, mock_fetch_email
    ):
        """Missing email_id doesn't crash the node."""
        mock_fetch_email.return_value = {
            "email_id": "parent_email_001",
            "request_type": "Unlock Account",
            "pos_code": "82445082",
            "pos_name": None,
            "otp_number": None,
            "error_message": None,
            "region": None,
        }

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
            reply_to="parent_email_001",
            region=None,
            feedback=None,
        )
        result = load_parent_request(state)
        assert result["request_type"] == "Unlock Account"
