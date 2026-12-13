"""
Tests for ``workflow.nodes.persist_final_status``.

Covers:
* :func:`persist_final_status` — the terminal LangGraph node that persists
  the final workflow status to the database
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

# Import guard: the suite skips this module until the node is implemented.
try:
    from workflow.nodes.persist_final_status import persist_final_status
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)
try:
    from workflow.state import WorkflowState
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


class TestPersistFinalStatus:
    """Tests for the ``persist_final_status`` node."""

    # ── Happy path — various final statuses ─────────────────────────────

    @patch("workflow.nodes.persist_final_status.update_completion")
    def test_persists_completed_status(
        self, mock_update_completion, extracted_state: WorkflowState
    ):
        """Persists 'completed' status to the database."""
        state = WorkflowState(**{**extracted_state, "status": "completed"})
        persist_final_status(state)

        mock_update_completion.assert_called_once_with(
            email_id="test_email_001",
            status="completed",
        )

    @patch("workflow.nodes.persist_final_status.update_completion")
    def test_persists_escalated_status(
        self, mock_update_completion, extracted_state: WorkflowState
    ):
        """Persists 'escalated' status to the database."""
        state = WorkflowState(**{**extracted_state, "status": "escalated"})
        persist_final_status(state)

        mock_update_completion.assert_called_once_with(
            email_id="test_email_001",
            status="escalated",
        )

    @patch("workflow.nodes.persist_final_status.update_completion")
    def test_persists_failed_status(
        self, mock_update_completion, extracted_state: WorkflowState
    ):
        """Persists 'failed' status to the database."""
        state = WorkflowState(**{**extracted_state, "status": "failed"})
        persist_final_status(state)

        mock_update_completion.assert_called_once_with(
            email_id="test_email_001",
            status="failed",
        )

    @patch("workflow.nodes.persist_final_status.update_completion")
    def test_returns_empty_dict(
        self, mock_update_completion, extracted_state: WorkflowState
    ):
        """Returns an empty dict since this is a terminal node."""
        state = WorkflowState(**{**extracted_state, "status": "completed"})
        result = persist_final_status(state)

        assert result == {}

    # ── Logging ─────────────────────────────────────────────────────────

    @patch("workflow.nodes.persist_final_status.update_completion")
    @patch("workflow.nodes.persist_final_status.log_event")
    def test_logs_completed_status(
        self,
        mock_log_event,
        mock_update_completion,
        extracted_state: WorkflowState,
    ):
        """Log event on persisting completed status."""
        state = WorkflowState(**{**extracted_state, "status": "completed"})
        persist_final_status(state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert "completed" in event["message"]

    @patch("workflow.nodes.persist_final_status.update_completion")
    @patch("workflow.nodes.persist_final_status.log_event")
    def test_logs_escalated_status(
        self,
        mock_log_event,
        mock_update_completion,
        extracted_state: WorkflowState,
    ):
        """Log event on persisting escalated status."""
        state = WorkflowState(**{**extracted_state, "status": "escalated"})
        persist_final_status(state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert "escalated" in event["message"]

    @patch("workflow.nodes.persist_final_status.update_completion")
    @patch("workflow.nodes.persist_final_status.log_event")
    def test_logs_failed_status(
        self,
        mock_log_event,
        mock_update_completion,
        extracted_state: WorkflowState,
    ):
        """Log event on persisting failed status."""
        state = WorkflowState(**{**extracted_state, "status": "failed"})
        persist_final_status(state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert "failed" in event["message"]

    @patch("workflow.nodes.persist_final_status.update_completion")
    @patch("workflow.nodes.persist_final_status.log_event")
    def test_log_contains_required_schema_keys(
        self,
        mock_log_event,
        mock_update_completion,
        extracted_state: WorkflowState,
    ):
        """Log event must contain all keys required by architecture.md."""
        state = WorkflowState(**{**extracted_state, "status": "completed"})
        persist_final_status(state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "persist_final_status"
        assert event["action"] == "Persist final workflow status"

    # ── Edge cases ──────────────────────────────────────────────────────

    @patch("workflow.nodes.persist_final_status.update_completion")
    def test_missing_email_id_handled_gracefully(
        self, mock_update_completion
    ):
        """Missing email_id does not crash the node."""
        # Explicit state: fixtures always provide an email_id. workflow_id
        # is omitted on purpose — the node defaults it to 'unknown'.
        state: WorkflowState = WorkflowState(
            email_id="",
            requester_email="",
            subject="",
            body="",
            raw_email="",
            timestamp="",
            status="completed",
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
        result = persist_final_status(state)

        assert result == {}
        mock_update_completion.assert_called_once_with(
            email_id="",
            status="completed",
        )

    @patch("workflow.nodes.persist_final_status.update_completion")
    def test_handles_non_standard_status(
        self, mock_update_completion, extracted_state: WorkflowState
    ):
        """Does not crash when status is an unexpected string."""
        state = WorkflowState(**{**extracted_state, "status": "unknown_status"})
        result = persist_final_status(state)

        assert result == {}
        mock_update_completion.assert_called_once_with(
            email_id="test_email_001",
            status="unknown_status",
        )

    @patch("workflow.nodes.persist_final_status.update_completion")
    def test_does_not_mutate_state(
        self, mock_update_completion, extracted_state: WorkflowState
    ):
        """The node does not modify any state fields (returns empty dict)."""
        state = WorkflowState(**{**extracted_state, "status": "completed"})
        # Snapshot the state before the call to detect any mutation.
        original = WorkflowState(**state)

        persist_final_status(state)

        assert state == original

    @patch("workflow.nodes.persist_final_status.update_completion")
    def test_update_completion_called_with_email_id(
        self, mock_update_completion, extracted_state: WorkflowState
    ):
        """update_completion is called with the email_id from state."""
        state = WorkflowState(**{**extracted_state, "status": "escalated"})
        persist_final_status(state)

        args, kwargs = mock_update_completion.call_args
        assert kwargs["email_id"] == "test_email_001"
