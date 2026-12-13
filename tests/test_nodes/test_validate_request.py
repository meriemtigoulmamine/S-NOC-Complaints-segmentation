"""
Tests for ``workflow.nodes.validate_request``.

Covers:
* :func:`validate_request` — the LangGraph node for deterministic validation
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

# Import guard: the suite skips this module until the node is implemented.
try:
    from workflow.nodes.validate_request import validate_request
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)
try:
    from workflow.state import WorkflowState
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


class TestValidateRequest:
    """Tests for the ``validate_request`` node.

    Validation is purely deterministic — no LLM or DB calls.
    """

    # ── Happy path ──────────────────────────────────────────────────────

    def test_valid_request_passes(self, extracted_state: WorkflowState):
        """Valid request with type and pos_code → validation_passed=True."""
        result = validate_request(extracted_state)

        assert result["validation_passed"] is True
        assert result["feedback"] == ""

    def test_valid_vpn_request_passes(self, extracted_state: WorkflowState):
        """VPN request type passes validation with all required fields."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "VPN",
            "pos_name": "Kiosque Al Djazair",
            "region": "Alger",
        })
        result = validate_request(state)

        assert result["validation_passed"] is True

    def test_valid_password_reset_request_passes(
        self, extracted_state: WorkflowState
    ):
        """Password Reset request type passes validation."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "Password Reset",
        })
        result = validate_request(state)

        assert result["validation_passed"] is True

    # ── Missing required fields ─────────────────────────────────────────

    def test_missing_request_type_fails(self, extracted_state: WorkflowState):
        """When request_type is None, validation fails."""
        state = WorkflowState(**{**extracted_state, "request_type": None})

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "request_type" in result["feedback"].lower()

    def test_empty_request_type_fails(self, extracted_state: WorkflowState):
        """Empty string request_type is treated like missing."""
        state = WorkflowState(**{**extracted_state, "request_type": ""})

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "request_type" in result["feedback"].lower()

    def test_missing_pos_code_fails(self, extracted_state: WorkflowState):
        """When pos_code is None, validation fails."""
        state = WorkflowState(**{**extracted_state, "pos_code": None})

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "pos_code" in result["feedback"].lower()

    def test_empty_pos_code_fails(self, extracted_state: WorkflowState):
        """Empty string pos_code is treated like missing."""
        state = WorkflowState(**{**extracted_state, "pos_code": ""})

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "pos_code" in result["feedback"].lower()

    # ── Invalid field values ────────────────────────────────────────────

    def test_invalid_request_type_fails(self, extracted_state: WorkflowState):
        """An unrecognised request_type fails validation."""
        state = WorkflowState(**{**extracted_state, "request_type": "Unknown"})

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "request_type" in result["feedback"].lower()

    def test_invalid_pos_code_too_short_fails(self, extracted_state: WorkflowState):
        """pos_code shorter than 8 digits fails validation."""
        state = WorkflowState(**{**extracted_state, "pos_code": "123"})

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "pos_code" in result["feedback"].lower()

    def test_invalid_pos_code_letters_fails(self, extracted_state: WorkflowState):
        """pos_code containing non-digit characters fails validation."""
        state = WorkflowState(**{**extracted_state, "pos_code": "abcd1234"})

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "pos_code" in result["feedback"].lower()

    # ── OTP-specific rules ──────────────────────────────────────────────

    def test_otp_request_missing_otp_number_fails(
        self, extracted_state: WorkflowState
    ):
        """OTP Issue request requires otp_number."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "OTP Update",
            "otp_number": None,
        })

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "otp_number" in result["feedback"].lower()

    def test_otp_request_empty_otp_number_fails(
        self, extracted_state: WorkflowState
    ):
        """OTP Issue with empty otp_number fails."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "OTP Update",
            "otp_number": "",
        })

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "otp_number" in result["feedback"].lower()

    def test_otp_request_invalid_otp_number_digits_fails(
        self, extracted_state: WorkflowState
    ):
        """otp_number must be exactly 9 digits."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "OTP Update",
            "otp_number": "05512345",  # only 8 digits
        })

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "otp_number" in result["feedback"].lower()

    def test_otp_request_invalid_otp_number_letters_fails(
        self, extracted_state: WorkflowState
    ):
        """otp_number with non-digit characters fails."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "OTP Update",
            "otp_number": "05512a456",
        })

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "otp_number" in result["feedback"].lower()

    def test_otp_request_valid_otp_passes(self, extracted_state: WorkflowState):
        """OTP Issue with valid 9-digit otp_number passes."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "OTP Update",
            "otp_number": "055123456",
        })

        result = validate_request(state)

        assert result["validation_passed"] is True
        assert result["feedback"] == ""

    # ── pos_name validation ─────────────────────────────────────────────

    def test_vpn_request_missing_pos_name_fails(self, extracted_state: WorkflowState):
        """VPN request requires pos_name."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "VPN",
            "pos_name": None,
        })

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "pos_name" in result["feedback"].lower()

    def test_vpn_request_empty_pos_name_fails(self, extracted_state: WorkflowState):
        """VPN request with empty pos_name fails."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "VPN",
            "pos_name": "",
        })

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "pos_name" in result["feedback"].lower()

    def test_vpn_request_valid_pos_name_passes(self, extracted_state: WorkflowState):
        """VPN request with valid pos_name passes."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "VPN",
            "pos_name": "Kiosque Al Djazair",
            "region": "Alger",
        })

        result = validate_request(state)

        assert result["validation_passed"] is True

    def test_non_vpn_none_pos_name_passes(self, extracted_state: WorkflowState):
        """Non-VPN request with None pos_name is acceptable."""
        state = WorkflowState(**{**extracted_state, "pos_name": None})

        result = validate_request(state)

        assert result["validation_passed"] is True

    def test_non_vpn_empty_pos_name_fails(self, extracted_state: WorkflowState):
        """Non-VPN request with empty string pos_name fails (provided but blank)."""
        state = WorkflowState(**{**extracted_state, "pos_name": ""})

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "pos_name" in result["feedback"].lower()

    def test_vpn_missing_region_fails(self, extracted_state: WorkflowState):
        """VPN request requires region."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "VPN",
            "region": None,
        })

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "region" in result["feedback"].lower()

    def test_vpn_empty_region_fails(self, extracted_state: WorkflowState):
        """VPN request with empty region fails."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "VPN",
            "region": "",
        })

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "region" in result["feedback"].lower()

    def test_vpn_valid_region_passes(self, extracted_state: WorkflowState):
        """VPN request with valid region passes."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "VPN",
            "region": "Alger",
        })

        result = validate_request(state)

        assert result["validation_passed"] is True

    def test_non_vpn_missing_region_passes(self, extracted_state: WorkflowState):
        """Non-VPN request with None region passes (region not required)."""
        state = WorkflowState(**{
            **extracted_state,
            "region": None,
        })

        result = validate_request(state)

        assert result["validation_passed"] is True

    # ── Multiple errors ─────────────────────────────────────────────────

    def test_multiple_validation_errors_in_feedback(
        self, extracted_state: WorkflowState
    ):
        """When multiple fields are invalid, feedback contains all errors."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": None,
            "pos_code": None,
            "pos_name": "",
        })

        result = validate_request(state)

        assert result["validation_passed"] is False
        # Feedback should mention all three problems
        feedback = result["feedback"].lower()
        assert "request_type" in feedback
        assert "pos_code" in feedback
        assert "pos_name" in feedback

    # ── Optional fields ─────────────────────────────────────────────────

    def test_error_message_optional_is_skipped(self, extracted_state: WorkflowState):
        """error_message is optional and not validated."""
        state = WorkflowState(**{
            **extracted_state,
            "error_message": None,
        })

        result = validate_request(state)

        assert result["validation_passed"] is True

    def test_error_message_content_ignored(self, extracted_state: WorkflowState):
        """Any value in error_message is accepted without validation."""
        state = WorkflowState(**{
            **extracted_state,
            "error_message": "Some random error text",
        })

        result = validate_request(state)

        assert result["validation_passed"] is True

    # ── Logging ─────────────────────────────────────────────────────────

    @patch("workflow.nodes.validate_request.log_event")
    def test_logs_validation_complete(self, mock_log_event, extracted_state: WorkflowState):
        """Log event is created after validation completes."""
        validate_request(extracted_state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"

    @patch("workflow.nodes.validate_request.log_event")
    def test_log_contains_required_schema_keys(
        self, mock_log_event, extracted_state: WorkflowState
    ):
        """Log event must contain all keys required by architecture.md."""
        validate_request(extracted_state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "validate_request"
        assert event["action"] == "Validate extracted request data"

    @patch("workflow.nodes.validate_request.log_event")
    def test_log_includes_validation_passed_in_details(
        self, mock_log_event, extracted_state: WorkflowState
    ):
        """Log event details include the validation_passed flag."""
        validate_request(extracted_state)

        event = mock_log_event.call_args[0][1]
        assert "validation_passed" in event["details"]

    @patch("workflow.nodes.validate_request.log_event")
    def test_log_includes_feedback_in_details(
        self, mock_log_event, extracted_state: WorkflowState
    ):
        """Log event details include the feedback string."""
        validate_request(extracted_state)

        event = mock_log_event.call_args[0][1]
        assert "feedback" in event["details"]

    # ── Edge cases ──────────────────────────────────────────────────────

    def test_unknown_email_id_does_not_crash(self):
        """Missing email_id doesn't crash the node."""
        # No fixture here: a valid state is built manually with an empty
        # email_id to prove the node does not require one.
        state: WorkflowState = WorkflowState(
            email_id="",
            workflow_id="",
            requester_email="",
            subject="",
            body="",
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
            region="Alger",
            validation_passed=False,
            feedback=None,
        )

        result = validate_request(state)
        assert result["validation_passed"] is True

    def test_whitespace_only_fields_treated_as_empty(
        self, extracted_state: WorkflowState
    ):
        """Fields with only whitespace are treated as empty/invalid."""
        state = WorkflowState(**{
            **extracted_state,
            "pos_code": "   ",  # spaces only
        })

        result = validate_request(state)

        assert result["validation_passed"] is False
        assert "pos_code" in result["feedback"].lower()

    def test_return_type_is_dict_with_expected_keys(
        self, extracted_state: WorkflowState
    ):
        """Node returns a dict with exactly feedback and validation_passed."""
        result = validate_request(extracted_state)

        assert isinstance(result, dict)
        assert "feedback" in result
        assert "validation_passed" in result
