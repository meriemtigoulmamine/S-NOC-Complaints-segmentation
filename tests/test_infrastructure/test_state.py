"""
Tests for ``workflow.state`` — the ``WorkflowState`` TypedDict.

These tests verify that the state can be constructed with valid data
and that its type annotations are consistent with the architecture
document.
"""

from __future__ import annotations

from workflow.state import WorkflowState


class TestWorkflowState:
    """Sanity checks for the ``WorkflowState`` TypedDict."""

    def test_can_instantiate_minimal(self):
        """Can create a WorkflowState with all required fields."""
        state = WorkflowState(
            email_id="test_001",
            workflow_id="",
            requester_email="user@djezzy.dz",
            subject="Test",
            body="Body",
            raw_email="{}",
            timestamp="2026-07-13T10:00:00Z",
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
        assert state["email_id"] == "test_001"
        assert state["status"] == "received"
        assert state["replies_count"] == 0
        assert state["whitelisted"] is False

    def test_all_fields_are_accessible(self, base_state: WorkflowState):
        """All fields defined in architecture.md + runtime fields are present."""
        expected_fields = {
            "email_id",
            "workflow_id",
            "requester_email",
            "subject",
            "body",
            "raw_email",
            "timestamp",
            "request_type",
            "pos_code",
            "pos_name",
            "otp_number",
            "error_message",
            "status",
            "replies_count",
            "reply_to",
            "whitelisted",
            "region",
            "validation_passed",
            "feedback",
        }
        assert set(base_state.keys()) == expected_fields, (
            f"Missing: {expected_fields - set(base_state.keys())}"
        )

    def test_extraction_fields_default_to_none(self, base_state: WorkflowState):
        """Optional fields that start as None before LLM extraction."""
        nullable = {
            "request_type",
            "pos_code",
            "pos_name",
            "otp_number",
            "error_message",
            "reply_to",
            "region",
            "feedback",
        }
        for field in nullable:
            assert base_state[field] is None, (
                f"{field} should be None initially"
            )

    def test_non_nullable_fields_have_defaults(self, base_state: WorkflowState):
        """Fields with no None type have sensible defaults."""
        assert base_state["email_id"] != ""
        assert isinstance(base_state["replies_count"], int)
        assert isinstance(base_state["whitelisted"], bool)
        assert base_state["status"] == "received"

    def test_can_set_all_fields(self):
        """Can populate every field with a meaningful value."""
        state = WorkflowState(
            email_id="email_001",
            workflow_id="wf_001",
            requester_email="animateur@djezzy.dz",
            subject="Compte bloqué",
            body="Veuillez débloquer le PDV 82445082",
            raw_email='{"raw": "data"}',
            timestamp="2026-07-13T10:00:00Z",
            request_type="Unlock Account",
            pos_code="82445082",
            pos_name="Kiosque Al Djazair",
            otp_number="055123456",
            error_message="Erreur 403",
            status="completed",
            replies_count=2,
            reply_to="parent_001",
            whitelisted=True,
            region="Alger",
            validation_passed=True,
            feedback="POS code is missing",
        )
        assert state["request_type"] == "Unlock Account"
        assert state["whitelisted"] is True
        assert state["replies_count"] == 2
        assert state["feedback"] == "POS code is missing"
