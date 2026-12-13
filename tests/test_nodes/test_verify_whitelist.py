"""
Tests for ``workflow.nodes.verify_whitelist``.

Covers:
* :func:`verify_whitelist` — checks AD for sender authorization
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

# Graceful import: if the node is not implemented yet, skip the whole module.
try:
    from workflow.nodes.verify_whitelist import verify_whitelist
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)
try:
    from workflow.state import WorkflowState
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


class TestVerifyWhitelist:
    """Tests for the ``verify_whitelist`` node."""

    # ── Happy path ──────────────────────────────────────────────────────

    @patch("workflow.nodes.verify_whitelist.check_whitelist")
    def test_user_found_in_ad_sets_whitelisted(
        self, mock_check_whitelist, base_state: WorkflowState
    ):
        """When AD returns whitelisted=True, state is updated accordingly."""
        mock_check_whitelist.return_value = {
            "whitelisted": True,
            "region": "Alger",
        }

        result = verify_whitelist(base_state)

        assert result["whitelisted"] is True
        assert result["region"] == "Alger"

    @patch("workflow.nodes.verify_whitelist.check_whitelist")
    def test_user_found_in_ad_different_regions(
        self, mock_check_whitelist, base_state: WorkflowState
    ):
        """Region from AD is correctly mapped for various regions."""
        for region in ("Alger", "Oran", "Constantine", "Setif"):
            mock_check_whitelist.return_value = {
                "whitelisted": True,
                "region": region,
            }

            result = verify_whitelist(base_state)

            assert result["whitelisted"] is True
            assert result["region"] == region

    @patch("workflow.nodes.verify_whitelist.check_whitelist")
    def test_calls_ad_with_requester_email(
        self, mock_check_whitelist, base_state: WorkflowState
    ):
        """check_whitelist is called with the requester_email from state."""
        mock_check_whitelist.return_value = {
            "whitelisted": True,
            "region": "Alger",
        }

        verify_whitelist(base_state)

        mock_check_whitelist.assert_called_once_with("animateur@djezzy.dz")

    # ── Error paths ─────────────────────────────────────────────────────

    @patch("workflow.nodes.verify_whitelist.check_whitelist")
    def test_user_not_found_in_ad(
        self, mock_check_whitelist, base_state: WorkflowState
    ):
        """When AD returns whitelisted=False, region is None."""
        mock_check_whitelist.return_value = {
            "whitelisted": False,
            "region": None,
        }

        result = verify_whitelist(base_state)

        assert result["whitelisted"] is False
        assert result["region"] is None

    def test_missing_requester_email_handled_gracefully(self):
        """When requester_email is missing/empty, does not raise."""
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
        # Should not raise
        result = verify_whitelist(state)
        assert isinstance(result, dict)

    # ── Logging ─────────────────────────────────────────────────────────

    @patch("workflow.nodes.verify_whitelist.check_whitelist")
    @patch("workflow.nodes.verify_whitelist.log_event")
    def test_logs_success_whitelisted(
        self,
        mock_log_event,
        mock_check_whitelist,
        base_state: WorkflowState,
    ):
        """Log event on successful whitelist check (user authorized)."""
        mock_check_whitelist.return_value = {
            "whitelisted": True,
            "region": "Alger",
        }

        verify_whitelist(base_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert event["details"]["whitelisted"] is True
        assert event["details"]["region"] == "Alger"

    @patch("workflow.nodes.verify_whitelist.check_whitelist")
    @patch("workflow.nodes.verify_whitelist.log_event")
    def test_logs_success_not_whitelisted(
        self,
        mock_log_event,
        mock_check_whitelist,
        base_state: WorkflowState,
    ):
        """Log event status is 'success' — node execution succeeded (AD
        check completed), even though the business result is not whitelisted."""
        mock_check_whitelist.return_value = {
            "whitelisted": False,
            "region": None,
        }

        verify_whitelist(base_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert event["details"]["whitelisted"] is False
        assert "not whitelisted" in event["message"].lower() or "escalat" in event["message"].lower()

    @patch("workflow.nodes.verify_whitelist.check_whitelist")
    @patch("workflow.nodes.verify_whitelist.log_event")
    def test_log_contains_required_schema_keys_on_success(
        self,
        mock_log_event,
        mock_check_whitelist,
        base_state: WorkflowState,
    ):
        """Log event must contain all keys required by architecture.md."""
        mock_check_whitelist.return_value = {
            "whitelisted": True,
            "region": "Alger",
        }

        verify_whitelist(base_state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "verify_whitelist"
        assert event["action"] == "Verify sender is whitelisted in Active Directory"

    @patch("workflow.nodes.verify_whitelist.check_whitelist")
    @patch("workflow.nodes.verify_whitelist.log_event")
    def test_log_contains_required_schema_keys_on_not_whitelisted(
        self,
        mock_log_event,
        mock_check_whitelist,
        base_state: WorkflowState,
    ):
        """Not-whitelisted log event also contains all required schema keys."""
        mock_check_whitelist.return_value = {
            "whitelisted": False,
            "region": None,
        }

        verify_whitelist(base_state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "verify_whitelist"
        assert event["action"] == "Verify sender is whitelisted in Active Directory"

    # ── Edge cases ──────────────────────────────────────────────────────

    @patch("workflow.nodes.verify_whitelist.check_whitelist")
    def test_region_none_for_non_whitelisted(
        self, mock_check_whitelist, base_state: WorkflowState
    ):
        """Non-whitelisted user always has region=None in result."""
        mock_check_whitelist.return_value = {
            "whitelisted": False,
            "region": None,
        }

        result = verify_whitelist(base_state)

        assert result["whitelisted"] is False
        assert result["region"] is None

    @patch("workflow.nodes.verify_whitelist.check_whitelist")
    def test_ad_service_unavailable_handled(
        self, mock_check_whitelist, base_state: WorkflowState
    ):
        """If AD service raises an exception, node handles gracefully."""
        mock_check_whitelist.side_effect = ConnectionError("AD unreachable")

        with pytest.raises(ConnectionError):
            verify_whitelist(base_state)

    @patch("workflow.nodes.verify_whitelist.check_whitelist")
    def test_empty_requester_email_passed_to_ad(
        self, mock_check_whitelist
    ):
        """Empty requester_email is passed to AD (no crash)."""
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
        mock_check_whitelist.return_value = {
            "whitelisted": False,
            "region": None,
        }

        verify_whitelist(state)

        mock_check_whitelist.assert_called_once_with("")
