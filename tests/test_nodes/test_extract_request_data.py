"""
Tests for ``workflow.nodes.extract_request_data``.

Covers:
* :func:`extract_request_data` — the LangGraph node for LLM extraction
"""

from __future__ import annotations

from unittest.mock import ANY, patch

import pytest

# Import guard: the suite skips this module until the node is implemented.
try:
    from workflow.nodes.extract_request_data import extract_request_data
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)
try:
    from workflow.state import WorkflowState
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


class TestExtractRequestData:
    """Tests for the ``extract_request_data`` node."""

    # ── Happy path ──────────────────────────────────────────────────────

    @patch("workflow.nodes.extract_request_data.extract_fields")
    def test_extracts_missing_fields(
        self, mock_extract_fields, base_state: WorkflowState
    ):
        """Extracts fields that are None in state."""
        mock_extract_fields.return_value = {
            "request_type": "Unlock Account",
            "pos_code": "82445082",
        }

        result = extract_request_data(base_state)

        assert result["request_type"] == "Unlock Account"
        assert result["pos_code"] == "82445082"

    @patch("workflow.nodes.extract_request_data.extract_fields")
    def test_calls_extract_fields_with_correct_args(
        self, mock_extract_fields, base_state: WorkflowState
    ):
        """Calls extract_fields with subject, body, state, and email_id."""
        mock_extract_fields.return_value = {"request_type": "Unlock Account"}

        extract_request_data(base_state)

        # ANY for existing_state/workflow_id: both are derived inside the
        # node from state, so their exact values are not asserted here.
        mock_extract_fields.assert_called_once_with(
            subject=base_state["subject"],
            body=base_state["body"],
            existing_state=ANY,
            workflow_id=ANY,
            email_id=base_state["email_id"],
        )

    @patch("workflow.nodes.extract_request_data.extract_fields")
    def test_success_returns_merged_fields(
        self, mock_extract_fields, base_state: WorkflowState
    ):
        """Returns every field that was extracted by the LLM tool."""
        mock_extract_fields.return_value = {
            "request_type": "VPN",
            "pos_code": "12345678",
            "pos_name": "Test POS",
            "otp_number": "055123456",
        }

        result = extract_request_data(base_state)

        assert result["request_type"] == "VPN"
        assert result["pos_code"] == "12345678"
        assert result["pos_name"] == "Test POS"
        assert result["otp_number"] == "055123456"

    # ── Early return when nothing to extract ─────────────────────────────

    def _with_all_fields(self, state: WorkflowState) -> WorkflowState:
        """Fill all 5 extractable fields in the given state."""
        # Fixtures leave otp_number and error_message empty; fill them so
        # every extractable field counts as populated.
        return WorkflowState(**{
            **state,
            "otp_number": "055123456",
            "error_message": "test error",
        })

    def test_all_fields_populated_returns_empty(self, extracted_state: WorkflowState):
        """When all extraction fields are populated, returns empty dict."""
        state = self._with_all_fields(extracted_state)
        result = extract_request_data(state)

        assert result == {}

    @patch("workflow.nodes.extract_request_data.extract_fields")
    def test_does_not_call_llm_when_all_fields_populated(
        self, mock_extract_fields, extracted_state: WorkflowState
    ):
        """When nothing to extract, LLM tool should not be invoked."""
        state = self._with_all_fields(extracted_state)
        extract_request_data(state)

        mock_extract_fields.assert_not_called()

    @patch("workflow.nodes.extract_request_data.logger")
    def test_logs_nothing_to_extract_when_all_populated(
        self, mock_logger, extracted_state: WorkflowState
    ):
        """All fields populated triggers an info log, not a log_event."""
        state = self._with_all_fields(extracted_state)
        extract_request_data(state)

        mock_logger.info.assert_called_once()
        message = mock_logger.info.call_args[0][0]
        assert "nothing" in message.lower()

    # ── Error paths ─────────────────────────────────────────────────────

    @patch("workflow.nodes.extract_request_data.extract_fields")
    def test_llm_raises_runtime_error_returns_failure(
        self, mock_extract_fields, base_state: WorkflowState
    ):
        """When extract_fields raises RuntimeError, returns failure status."""
        mock_extract_fields.side_effect = RuntimeError("API failed")

        result = extract_request_data(base_state)

        assert result["status"] == "failed"

    @patch("workflow.nodes.extract_request_data.extract_fields")
    def test_llm_raises_runtime_error_does_not_re_raise(
        self, mock_extract_fields, base_state: WorkflowState
    ):
        """Node handles the exception gracefully without propagating."""
        mock_extract_fields.side_effect = RuntimeError("API failed")

        # Should not raise
        extract_request_data(base_state)

    # ── Partial extraction ──────────────────────────────────────────────

    @patch("workflow.nodes.extract_request_data.extract_fields")
    def test_partial_extraction_returns_only_extracted(
        self, mock_extract_fields, base_state: WorkflowState
    ):
        """Only extracted fields are returned; remaining stay None in state."""
        mock_extract_fields.return_value = {"request_type": "VPN"}

        result = extract_request_data(base_state)

        assert result == {"request_type": "VPN"}

    @patch("workflow.nodes.extract_request_data.extract_fields")
    def test_extract_fields_returns_empty_dict(
        self, mock_extract_fields, base_state: WorkflowState
    ):
        """When LLM finds nothing extractable, node returns empty dict."""
        mock_extract_fields.return_value = {}

        result = extract_request_data(base_state)

        assert result == {}

    # ── Logging ─────────────────────────────────────────────────────────

    @patch("workflow.nodes.extract_request_data.extract_fields")
    @patch("workflow.nodes.extract_request_data.log_event")
    def test_logs_success_with_fields_extracted(
        self, mock_log_event, mock_extract_fields, base_state: WorkflowState
    ):
        """Log event on successful extraction includes fields_extracted."""
        mock_extract_fields.return_value = {
            "request_type": "Unlock Account",
            "pos_code": "82445082",
        }

        extract_request_data(base_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"
        assert "fields_extracted" in event["details"]
        assert event["details"]["fields_extracted"] == ["request_type", "pos_code"]

    @patch("workflow.nodes.extract_request_data.extract_fields")
    @patch("workflow.nodes.extract_request_data.log_event")
    def test_logs_failure(
        self, mock_log_event, mock_extract_fields, base_state: WorkflowState
    ):
        """Log event when extraction fails with RuntimeError."""
        mock_extract_fields.side_effect = RuntimeError("API failed")

        extract_request_data(base_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "failure"
        assert "fail" in event["message"].lower()

    @patch("workflow.nodes.extract_request_data.extract_fields")
    @patch("workflow.nodes.extract_request_data.log_event")
    def test_log_contains_required_schema_keys_on_success(
        self, mock_log_event, mock_extract_fields, base_state: WorkflowState
    ):
        """Success log event must contain all keys required by architecture.md."""
        mock_extract_fields.return_value = {"request_type": "VPN"}

        extract_request_data(base_state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "extract_request_data"
        assert event["action"] == "Extract request information"

    @patch("workflow.nodes.extract_request_data.extract_fields")
    @patch("workflow.nodes.extract_request_data.log_event")
    def test_log_contains_required_schema_keys_on_failure(
        self, mock_log_event, mock_extract_fields, base_state: WorkflowState
    ):
        """Failure log event also contains required schema keys."""
        mock_extract_fields.side_effect = RuntimeError("API failed")

        extract_request_data(base_state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )

    # ── Triggers on any missing of 5 fields ─────────────────────────────

    @patch("workflow.nodes.extract_request_data.extract_fields")
    def test_triggers_extraction_when_only_otp_missing(
        self, mock_extract_fields, extracted_state: WorkflowState
    ):
        """When 3 required fields are filled but otp_number is missing, LLM is still called."""
        mock_extract_fields.return_value = {"otp_number": "055123456"}

        state = WorkflowState(**{
            **extracted_state,
            "otp_number": None,
        })

        result = extract_request_data(state)

        mock_extract_fields.assert_called_once()
        assert result["otp_number"] == "055123456"

    @patch("workflow.nodes.extract_request_data.extract_fields")
    def test_triggers_extraction_when_only_error_msg_missing(
        self, mock_extract_fields, extracted_state: WorkflowState
    ):
        """When 3 required fields are filled but error_message is missing, LLM is still called."""
        mock_extract_fields.return_value = {"error_message": "Connection timeout"}

        state = WorkflowState(**{
            **extracted_state,
            "error_message": None,
        })

        result = extract_request_data(state)

        mock_extract_fields.assert_called_once()
        assert result["error_message"] == "Connection timeout"

    # ── Edge cases ──────────────────────────────────────────────────────

    @patch("workflow.nodes.extract_request_data.extract_fields")
    def test_empty_string_value_not_considered_populated(
        self, mock_extract_fields, base_state: WorkflowState
    ):
        """Fields with empty string are treated as missing (like None)."""
        mock_extract_fields.return_value = {"request_type": "VPN"}

        state = WorkflowState(**{
            **base_state,
            "request_type": "",
            "pos_code": None,
        })

        result = extract_request_data(state)

        # Should still call LLM and return extracted fields
        assert result["request_type"] == "VPN"

    @patch("workflow.nodes.extract_request_data.extract_fields")
    def test_unknown_email_id_does_not_crash(
        self, mock_extract_fields
    ):
        """When email_id is missing/empty, node handles gracefully."""
        mock_extract_fields.return_value = {"request_type": "Test"}

        # Build the state explicitly: fixtures always carry a valid
        # email_id, so an empty one is created manually here.
        state: WorkflowState = WorkflowState(
            email_id="",
            workflow_id="",
            requester_email="",
            subject="Test subject",
            body="Test body",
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
            validation_passed=False,
            feedback=None,
        )

        result = extract_request_data(state)
        assert result["request_type"] == "Test"
