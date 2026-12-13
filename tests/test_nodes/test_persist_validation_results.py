"""
Tests for ``workflow.nodes.persist_validation_results``.

Covers:
* :func:`persist_validation_results` — persists feedback and status to DB
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

# Import guard: the suite skips this module until the node is implemented.
try:
    from workflow.nodes.persist_validation_results import persist_validation_results
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)
try:
    from workflow.state import WorkflowState
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


class TestPersistValidationResults:
    """Tests for the ``persist_validation_results`` node."""

    # ── Happy path — validation passed ──────────────────────────────────

    # Decorators apply bottom-up: update_extraction (bottom decorator) is
    # patched first, so its mock is the first argument of the test.
    @patch("workflow.nodes.persist_validation_results.update_feedback")
    @patch("workflow.nodes.persist_validation_results.update_extraction")
    def test_passed_writes_all_fields(
        self, mock_update_extraction, mock_update_feedback, extracted_state: WorkflowState
    ):
        """When validation passed, all 5 fields + feedback='valid' are persisted."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "VPN",
            "pos_code": "82445082",
            "pos_name": "Kiosque Al Djazair",
            "otp_number": None,
            "error_message": None,
            "feedback": "valid",
            "validation_passed": True,
        })

        persist_validation_results(state)

        mock_update_feedback.assert_called_once_with(
            email_id="test_email_001",
            feedback="valid",
            status="processing",
        )
        mock_update_extraction.assert_called_once_with(
            email_id="test_email_001",
            request_type="VPN",
            pos_code="82445082",
            pos_name="Kiosque Al Djazair",
            otp_number=None,
            error_message=None,
            status="processing",
        )

    @patch("workflow.nodes.persist_validation_results.update_feedback")
    @patch("workflow.nodes.persist_validation_results.update_extraction")
    def test_passed_returns_processing_status(
        self, mock_update_extraction, mock_update_feedback, extracted_state: WorkflowState
    ):
        """When validation passed, node returns status='processing'."""
        state = WorkflowState(**{
            **extracted_state,
            "feedback": "valid",
            "validation_passed": True,
        })

        result = persist_validation_results(state)

        assert result["status"] == "processing"

    # ── Happy path — validation failed ──────────────────────────────────

    @patch("workflow.nodes.persist_validation_results.update_feedback")
    @patch("workflow.nodes.persist_validation_results.update_extraction")
    def test_failed_sets_awaiting_status(
        self, mock_update_extraction, mock_update_feedback, extracted_state: WorkflowState
    ):
        """When validation failed, status='awaiting_reply' is persisted."""
        state = WorkflowState(**{
            **extracted_state,
            "feedback": "POS code is missing.",
            "validation_passed": False,
        })

        persist_validation_results(state)

        mock_update_feedback.assert_called_once_with(
            email_id="test_email_001",
            feedback="POS code is missing.",
            status="awaiting_reply",
        )

    @patch("workflow.nodes.persist_validation_results.update_feedback")
    @patch("workflow.nodes.persist_validation_results.update_extraction")
    def test_failed_returns_awaiting_status(
        self, mock_update_extraction, mock_update_feedback, extracted_state: WorkflowState
    ):
        """When validation failed, node returns status='awaiting_reply'."""
        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Missing fields.",
            "validation_passed": False,
        })

        result = persist_validation_results(state)

        assert result["status"] == "awaiting_reply"

    # ── Edge cases ──────────────────────────────────────────────────────

    @patch("workflow.nodes.persist_validation_results.update_feedback")
    @patch("workflow.nodes.persist_validation_results.update_extraction")
    def test_missing_email_id_handled_gracefully(
        self, mock_update_extraction, mock_update_feedback
    ):
        """Missing or empty email_id does not crash the node."""
        # Explicit state: fixtures always set email_id/workflow_id, so a
        # state without them is constructed manually here.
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
            region=None,
            validation_passed=False,
            feedback="Some error",
        )

        # Should not raise
        result = persist_validation_results(state)

        assert "status" in result
        mock_update_feedback.assert_called_once()

    @patch("workflow.nodes.persist_validation_results.update_feedback")
    @patch("workflow.nodes.persist_validation_results.update_extraction")
    def test_empty_feedback_is_persisted(
        self, mock_update_extraction, mock_update_feedback, extracted_state: WorkflowState
    ):
        """Empty feedback string is still persisted to DB."""
        state = WorkflowState(**{
            **extracted_state,
            "feedback": "",
            "validation_passed": True,
        })

        persist_validation_results(state)

        mock_update_feedback.assert_called_once()
        args, kwargs = mock_update_feedback.call_args
        assert kwargs["feedback"] == ""

    @patch("workflow.nodes.persist_validation_results.update_feedback")
    @patch("workflow.nodes.persist_validation_results.update_extraction")
    def test_defaults_to_awaiting_when_validation_passed_missing(
        self, mock_update_extraction, mock_update_feedback, extracted_state: WorkflowState
    ):
        """When validation_passed is not in state, default to failure path."""
        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Missing fields.",
            # remove validation_passed by using base state + specific overrides
        })
        # Remove validation_passed from the state
        state.pop("validation_passed", None)  # type: ignore[misc]

        result = persist_validation_results(state)

        # Should treat missing validation_passed as False (failure path)
        assert result["status"] == "awaiting_reply"
        mock_update_feedback.assert_called_once_with(
            email_id="test_email_001",
            feedback="Missing fields.",
            status="awaiting_reply",
        )

    @patch("workflow.nodes.persist_validation_results.update_feedback")
    @patch("workflow.nodes.persist_validation_results.update_extraction")
    def test_feedback_with_special_characters(
        self, mock_update_extraction, mock_update_feedback, extracted_state: WorkflowState
    ):
        """Feedback with special characters is persisted correctly."""
        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Erreur: l'OTP n'est pas valide (numéro: 055123456).",
            "validation_passed": False,
        })

        persist_validation_results(state)

        mock_update_feedback.assert_called_once_with(
            email_id="test_email_001",
            feedback="Erreur: l'OTP n'est pas valide (numéro: 055123456).",
            status="awaiting_reply",
        )

    # ── Logging ─────────────────────────────────────────────────────────

    @patch("workflow.nodes.persist_validation_results.update_feedback")
    @patch("workflow.nodes.persist_validation_results.update_extraction")
    @patch("workflow.nodes.persist_validation_results.log_event")
    def test_logs_success(
        self, mock_log_event, mock_update_extraction, mock_update_feedback, extracted_state: WorkflowState
    ):
        """Log event is created after successful persistence."""
        state = WorkflowState(**{
            **extracted_state,
            "feedback": "valid",
            "validation_passed": True,
        })

        persist_validation_results(state)

        mock_log_event.assert_called_once()
        event = mock_log_event.call_args[0][1]
        assert event["status"] == "success"

    @patch("workflow.nodes.persist_validation_results.update_feedback")
    @patch("workflow.nodes.persist_validation_results.update_extraction")
    @patch("workflow.nodes.persist_validation_results.log_event")
    def test_log_contains_required_schema_keys(
        self, mock_log_event, mock_update_extraction, mock_update_feedback, extracted_state: WorkflowState
    ):
        """Log event must contain all keys required by architecture.md."""
        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Error found",
            "validation_passed": False,
        })

        persist_validation_results(state)

        event = mock_log_event.call_args[0][1]
        required_keys = {
            "timestamp", "workflow_id", "email_id", "node",
            "action", "status", "duration_ms", "message",
            "details",
        }
        assert required_keys.issubset(event.keys()), (
            f"Missing keys: {required_keys - event.keys()}"
        )
        assert event["node"] == "persist_validation_results"
        assert event["action"] == "Persist validation results"

    @patch("workflow.nodes.persist_validation_results.update_feedback")
    @patch("workflow.nodes.persist_validation_results.update_extraction")
    @patch("workflow.nodes.persist_validation_results.log_event")
    def test_log_includes_persisted_status(
        self, mock_log_event, mock_update_extraction, mock_update_feedback, extracted_state: WorkflowState
    ):
        """Log event details include the persisted status."""
        state = WorkflowState(**{
            **extracted_state,
            "feedback": "valid",
            "validation_passed": True,
        })

        persist_validation_results(state)

        event = mock_log_event.call_args[0][1]
        assert event["details"]["status"] == "processing"

    @patch("workflow.nodes.persist_validation_results.update_feedback")
    @patch("workflow.nodes.persist_validation_results.update_extraction")
    @patch("workflow.nodes.persist_validation_results.log_event")
    def test_log_includes_feedback_length(
        self, mock_log_event, mock_update_extraction, mock_update_feedback, extracted_state: WorkflowState
    ):
        """Log event details include the length of the feedback string."""
        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Error: missing fields",
            "validation_passed": False,
        })

        persist_validation_results(state)

        event = mock_log_event.call_args[0][1]
        assert event["details"]["feedback_length"] == 21

    # ── Database interaction ────────────────────────────────────────────

    @patch("workflow.nodes.persist_validation_results.update_feedback")
    @patch("workflow.nodes.persist_validation_results.update_extraction")
    def test_update_feedback_called_exactly_once(
        self, mock_update_extraction, mock_update_feedback, extracted_state: WorkflowState
    ):
        """The DB write should happen exactly once per call."""
        state = WorkflowState(**{
            **extracted_state,
            "feedback": "Error",
            "validation_passed": False,
        })

        persist_validation_results(state)

        mock_update_feedback.assert_called_once()

    @patch("workflow.nodes.persist_validation_results.update_feedback")
    @patch("workflow.nodes.persist_validation_results.update_extraction")
    def test_passed_writes_valid_feedback(
        self, mock_update_extraction, mock_update_feedback, extracted_state: WorkflowState
    ):
        """When validation passed, feedback is 'valid'."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "VPN",
            "pos_code": "82445082",
            "pos_name": "Kiosque Al Djazair",
            "otp_number": None,
            "error_message": None,
            "feedback": "valid",
            "validation_passed": True,
        })

        persist_validation_results(state)

        mock_update_feedback.assert_called_once_with(
            email_id="test_email_001",
            feedback="valid",
            status="processing",
        )

    @patch("workflow.nodes.persist_validation_results.update_extraction")
    @patch("workflow.nodes.persist_validation_results.update_feedback")
    def test_stores_all_extracted_fields_on_pass(
        self,
        mock_update_feedback,
        mock_update_extraction,
        extracted_state: WorkflowState,
    ):
        """All 5 extracted fields are persisted on validation pass."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "VPN",
            "pos_code": "82445082",
            "pos_name": "Kiosque Al Djazair",
            "otp_number": "055123456",
            "error_message": "Connection error",
            "feedback": "valid",
            "validation_passed": True,
        })

        persist_validation_results(state)

        mock_update_extraction.assert_called_once_with(
            email_id="test_email_001",
            request_type="VPN",
            pos_code="82445082",
            pos_name="Kiosque Al Djazair",
            otp_number="055123456",
            error_message="Connection error",
            status="processing",
        )

    @patch("workflow.nodes.persist_validation_results.update_extraction")
    @patch("workflow.nodes.persist_validation_results.update_feedback")
    def test_stores_fields_even_on_failure(
        self,
        mock_update_feedback,
        mock_update_extraction,
        extracted_state: WorkflowState,
    ):
        """On validation failure, extracted fields are still persisted."""
        state = WorkflowState(**{
            **extracted_state,
            "request_type": "Unlock Account",
            "pos_code": "82445082",
            "pos_name": "Kiosque Al Djazair",
            "otp_number": None,
            "error_message": None,
            "feedback": "Validation failed:\n- region is missing.",
            "validation_passed": False,
        })

        persist_validation_results(state)

        mock_update_extraction.assert_called_once_with(
            email_id="test_email_001",
            request_type="Unlock Account",
            pos_code="82445082",
            pos_name="Kiosque Al Djazair",
            otp_number=None,
            error_message=None,
            status="awaiting_reply",
        )
