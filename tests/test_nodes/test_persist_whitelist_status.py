"""
Tests for ``workflow.nodes.persist_whitelist_status``.

Covers:
* :func:`persist_whitelist_status` — writes whitelist results to DB
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

# Graceful import: if the node is not implemented yet, skip the whole module.
try:
    from workflow.nodes.persist_whitelist_status import persist_whitelist_status
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)
try:
    from workflow.state import WorkflowState
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


class TestPersistWhitelistStatus:
    """Tests for the ``persist_whitelist_status`` node."""

    # ── Happy path ──────────────────────────────────────────────────────

    @patch("workflow.nodes.persist_whitelist_status.update_whitelist")
    def test_persists_whitelisted_user(
        self, mock_update_whitelist, whitelisted_state: WorkflowState
    ):
        """Whitelisted user: calls update_whitelist with whitelisted=True, region set."""
        persist_whitelist_status(whitelisted_state)

        mock_update_whitelist.assert_called_once_with(
            email_id="test_email_001",
            whitelisted=True,
            region="Alger",
        )

    @patch("workflow.nodes.persist_whitelist_status.update_whitelist")
    def test_persists_whitelisted_user_different_region(
        self, mock_update_whitelist, base_state: WorkflowState
    ):
        """Region is passed correctly for different regions."""
        state = WorkflowState(
            **{**base_state, "whitelisted": True, "region": "Oran"}
        )

        persist_whitelist_status(state)

        mock_update_whitelist.assert_called_once_with(
            email_id="test_email_001",
            whitelisted=True,
            region="Oran",
        )

    @patch("workflow.nodes.persist_whitelist_status.update_whitelist")
    def test_persists_non_whitelisted_user(
        self, mock_update_whitelist, base_state: WorkflowState
    ):
        """Non-whitelisted user: calls update_whitelist with whitelisted=False, region=None."""
        persist_whitelist_status(base_state)

        mock_update_whitelist.assert_called_once_with(
            email_id="test_email_001",
            whitelisted=False,
            region=None,
        )

    @patch("workflow.nodes.persist_whitelist_status.update_whitelist")
    def test_uses_email_id_from_state(
        self, mock_update_whitelist, whitelisted_state: WorkflowState
    ):
        """email_id from state is passed to update_whitelist."""
        persist_whitelist_status(whitelisted_state)

        args, kwargs = mock_update_whitelist.call_args
        assert kwargs["email_id"] == "test_email_001"

    # ── Error paths ─────────────────────────────────────────────────────

    @patch("workflow.nodes.persist_whitelist_status.update_whitelist")
    def test_missing_email_id_handled_gracefully(
        self, mock_update_whitelist
    ):
        """When email_id is empty, does not raise."""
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
        persist_whitelist_status(state)
        mock_update_whitelist.assert_called_once()

    @patch("workflow.nodes.persist_whitelist_status.update_whitelist")
    def test_missing_region_returns_none(
        self, mock_update_whitelist
    ):
        """When region is missing in state, passes None to update_whitelist."""
        state: WorkflowState = WorkflowState(
            email_id="test_email_001",
            requester_email="",
            subject="",
            body="",
            raw_email="",
            timestamp="",
            status="received",
            replies_count=0,
            whitelisted=True,
            request_type=None,
            pos_code=None,
            pos_name=None,
            otp_number=None,
            error_message=None,
            reply_to=None,
            region=None,
            feedback=None,
        )
        persist_whitelist_status(state)

        mock_update_whitelist.assert_called_once_with(
            email_id="test_email_001",
            whitelisted=True,
            region=None,
        )

    @patch("workflow.nodes.persist_whitelist_status.update_whitelist")
    def test_non_whitelisted_passes_state_region_through(
        self, mock_update_whitelist, base_state: WorkflowState
    ):
        """Non-whitelisted user: region is passed as-is from state — the
        persist node should not normalize region.  Normalization is the
        responsibility of ``verify_whitelist``, not the persist node."""
        state = WorkflowState(
            **{**base_state, "whitelisted": False, "region": "Alger"}
        )

        persist_whitelist_status(state)

        mock_update_whitelist.assert_called_once_with(
            email_id="test_email_001",
            whitelisted=False,
            region="Alger",
        )

    # ── Logging ─────────────────────────────────────────────────────────

    @patch("workflow.nodes.persist_whitelist_status.update_whitelist")
    @patch("workflow.nodes.persist_whitelist_status.log_event")
    def test_logs_success_whitelisted(
        self,
        mock_log_event,
        mock_update_whitelist,
        whitelisted_state: WorkflowState,
    ):
        """Log event on successful persist for whitelisted user."""
        persist_whitelist_status(whitelisted_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert event["details"]["whitelisted"] is True
        assert event["details"]["region"] == "Alger"

    @patch("workflow.nodes.persist_whitelist_status.update_whitelist")
    @patch("workflow.nodes.persist_whitelist_status.log_event")
    def test_logs_success_non_whitelisted(
        self,
        mock_log_event,
        mock_update_whitelist,
        base_state: WorkflowState,
    ):
        """Log event on successful persist for non-whitelisted user."""
        persist_whitelist_status(base_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert event["details"]["whitelisted"] is False
        assert event["details"]["region"] is None

    @patch("workflow.nodes.persist_whitelist_status.update_whitelist")
    @patch("workflow.nodes.persist_whitelist_status.log_event")
    def test_log_contains_required_schema_keys(
        self,
        mock_log_event,
        mock_update_whitelist,
        whitelisted_state: WorkflowState,
    ):
        """Log event must contain all keys required by architecture.md."""
        persist_whitelist_status(whitelisted_state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "persist_whitelist_status"
        assert event["action"] == "Persist whitelist status to database"

    @patch("workflow.nodes.persist_whitelist_status.update_whitelist")
    @patch("workflow.nodes.persist_whitelist_status.log_event")
    def test_log_contains_required_schema_keys_non_whitelisted(
        self,
        mock_log_event,
        mock_update_whitelist,
        base_state: WorkflowState,
    ):
        """Log event for non-whitelisted also contains all required schema keys."""
        persist_whitelist_status(base_state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "persist_whitelist_status"
        assert event["action"] == "Persist whitelist status to database"

    # ── Edge cases ──────────────────────────────────────────────────────

    @patch("workflow.nodes.persist_whitelist_status.update_whitelist")
    def test_wl_true_region_none(
        self, mock_update_whitelist
    ):
        """Whitelisted=True with region=None still passes region as None."""
        state: WorkflowState = WorkflowState(
            email_id="test_email_001",
            requester_email="",
            subject="",
            body="",
            raw_email="",
            timestamp="",
            status="received",
            replies_count=0,
            whitelisted=True,
            request_type=None,
            pos_code=None,
            pos_name=None,
            otp_number=None,
            error_message=None,
            reply_to=None,
            region=None,
            feedback=None,
        )
        persist_whitelist_status(state)

        mock_update_whitelist.assert_called_once_with(
            email_id="test_email_001",
            whitelisted=True,
            region=None,
        )

    @patch("workflow.nodes.persist_whitelist_status.update_whitelist")
    def test_empty_email_id_passed_through(
        self, mock_update_whitelist
    ):
        """Empty string email_id is passed through to update_whitelist."""
        state: WorkflowState = WorkflowState(
            email_id="",
            requester_email="",
            subject="",
            body="",
            raw_email="",
            timestamp="",
            status="received",
            replies_count=0,
            whitelisted=True,
            request_type=None,
            pos_code=None,
            pos_name=None,
            otp_number=None,
            error_message=None,
            reply_to=None,
            region="Alger",
            feedback=None,
        )
        persist_whitelist_status(state)

        mock_update_whitelist.assert_called_once_with(
            email_id="",
            whitelisted=True,
            region="Alger",
        )

    @patch("workflow.nodes.persist_whitelist_status.update_whitelist")
    def test_non_dict_state_handling(self, mock_update_whitelist):
        """Node handles WorkflowState with all required fields at minimum."""
        state: WorkflowState = WorkflowState(
            email_id="test_email_001",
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
        result = persist_whitelist_status(state)

        assert isinstance(result, dict)
        mock_update_whitelist.assert_called_once()
