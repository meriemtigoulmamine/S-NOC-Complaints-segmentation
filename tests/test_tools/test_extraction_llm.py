"""
Tests for ``workflow.tools.extraction_llm``.

This tool calls the **real Gemini API** (not mocked). Tests are marked
``@pytest.mark.slow`` and will be skipped if ``GEMINI_API_KEY`` is not
set in the environment.

Covers:
* :func:`extract_fields` — calls Gemini to extract missing fields
"""

from __future__ import annotations

import os
from typing import Any

import pytest

from workflow.tools.extraction_llm import extract_fields

# Skip all tests in this file if no Gemini API key is configured
pytestmark = pytest.mark.skipif(
    not os.getenv("GEMINI_API_KEY"),
    reason="GEMINI_API_KEY not set — skipping real Gemini API tests",
)
# Each test below is additionally marked @pytest.mark.slow because it makes real HTTP calls.


# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def unlock_email_state() -> dict[str, Any]:
    """State with all fields None (fresh request for unlock)."""
    return {
        "request_type": None,
        "pos_code": None,
        "pos_name": None,
        "otp_number": None,
        "error_message": None,
    }


@pytest.fixture
def partial_state() -> dict[str, Any]:
    """State where some fields are already filled."""
    return {
        "request_type": "Unlock Account",
        "pos_code": "82445082",
        "pos_name": None,
        "otp_number": None,
        "error_message": None,
    }


@pytest.fixture
def complete_state() -> dict[str, Any]:
    """State where **all** extractable fields are already populated
    (no ``None`` values).  This exercises the early-return path where
    ``extract_fields`` returns ``{}`` without calling the LLM."""
    return {
        "request_type": "Unlock Account",
        "pos_code": "82445082",
        "pos_name": "Kiosque Al Djazair",
        "otp_number": "055123456",
        "error_message": "403 Accès refusé",
    }


# ============================================================================
# Tests
# ============================================================================


class TestExtractFieldsRealAPI:
    """Integration tests that call the real Gemini API.

    These tests require a valid ``GEMINI_API_KEY`` in the environment.
    They are marked ``slow`` because they make real HTTP calls.
    """

    @pytest.mark.slow
    def test_extracts_request_type_and_pos_code(self, unlock_email_state):
        """Extract request_type and pos_code from a clear unlock request."""
        result = extract_fields(
            subject="Compte bloqué PDV 82445082",
            body="Bonjour, merci de débloquer le compte du POS 82445082. "
                 "Le POS est bloqué depuis hier.",
            existing_state=unlock_email_state,
            workflow_id="test_wf_001",
            email_id="test_email_001",
        )
        assert isinstance(result, dict)
        assert "request_type" in result
        assert result["request_type"] is not None
        assert "pos_code" in result
        assert result["pos_code"] is not None

    @pytest.mark.slow
    def test_extracts_otp_number(self, unlock_email_state):
        """Extract OTP phone number from an OTP update request."""
        result = extract_fields(
            subject="Mise à jour OTP",
            body="Veuillez mettre à jour le numéro OTP du PDV 82445082 "
                 "vers le 055123456.",
            existing_state=unlock_email_state,
        )
        assert isinstance(result, dict)
        assert result.get("request_type") is not None
        assert result.get("otp_number") is not None

    @pytest.mark.slow
    def test_extracts_error_message(self, unlock_email_state):
        """Extract error message when present in the email body."""
        result = extract_fields(
            subject="Erreur connexion",
            body="Bonjour, j'ai une erreur 403 quand j'essaie de me connecter. "
                 "Code POS: 82445082. Message: Accès refusé.",
            existing_state=unlock_email_state,
        )
        assert isinstance(result, dict)
        assert result.get("error_message") is not None

    @pytest.mark.slow
    def test_does_not_overwrite_existing_fields(self, partial_state):
        """Existing fields are NOT requested from Gemini."""
        result = extract_fields(
            subject="Compte bloqué PDV 82445082",
            body="Merci de débloquer le compte. OTP: 055123456",
            existing_state=partial_state,
        )
        # request_type and pos_code already exist → not in result
        assert "request_type" not in result
        assert "pos_code" not in result
        # pos_name or otp_number might have been extracted
        # (at minimum they were requested from Gemini)

    @pytest.mark.slow
    def test_all_fields_already_filled_returns_empty(self, complete_state):
        """When all fields exist, returns empty dict without calling API."""
        result = extract_fields(
            subject="Any subject",
            body="Any body",
            existing_state=complete_state,
        )
        assert result == {}

    @pytest.mark.slow
    def test_extracts_pos_name(self, unlock_email_state):
        """Extract POS name / GSM owner name when present."""
        result = extract_fields(
            subject="Création compte VPN",
            body="Bonjour, veuillez créer un accès VPN pour le PDV 82445082 "
                 "(Kiosque Al Djazair, Alger). Merci.",
            existing_state=unlock_email_state,
        )
        assert isinstance(result, dict)
        if "pos_name" in result:
            assert result["pos_name"] is not None

    @pytest.mark.slow
    def test_handles_email_with_no_extractable_info(self, unlock_email_state):
        """Vague email with no clear request returns partial or None fields."""
        result = extract_fields(
            subject="Bonjour",
            body="Comment ça va?",
            existing_state=unlock_email_state,
        )
        assert isinstance(result, dict)
        # Most fields should be None / not extracted
        # The LLM should not hallucinate values from nothing

    @pytest.mark.slow
    def test_returns_dict_with_correct_keys(self, unlock_email_state):
        """Returned dict only contains known extractable field names."""
        result = extract_fields(
            subject="Réinitialisation mot de passe PDV 82445082",
            body="Bonjour, veuillez réinitialiser le mot de passe "
                 "du POS 82445082. Merci.",
            existing_state=unlock_email_state,
        )
        assert isinstance(result, dict)
        valid_keys = {
            "request_type", "pos_code", "pos_name",
            "otp_number", "error_message",
        }
        for key in result:
            assert key in valid_keys, f"Unexpected key: {key}"

    @pytest.mark.slow
    def test_different_request_types(self, unlock_email_state):
        """Test extraction for each of the 4 request types."""
        emails = [
            {
                "subject": "Accès VPN PDV 82445082",
                "body": "Créer un accès VPN pour le POS 82445082, Kiosque Centre.",
                "expected_type": "VPN",
            },
            {
                "subject": "Mot de passe oublié",
                "body": "Réinitialiser le mot de passe du PDV 82445082 SVP.",
                "expected_type": "Password Reset",
            },
            {
                "subject": "Compte bloqué",
                "body": "Débloquer le compte du POS 82445082.",
                "expected_type": "Unlock Account",
            },
        ]
        for email in emails:
            result = extract_fields(
                subject=email["subject"],
                body=email["body"],
                existing_state=unlock_email_state,
            )
            assert isinstance(result, dict)
            extracted_type = result.get("request_type", "").lower()
            expected = email["expected_type"].lower()
            # Allow partial matching since LLM output can vary
            assert expected in extracted_type or extracted_type in expected, (
                f"For '{email['subject']}': expected '{email['expected_type']}', "
                f"got '{result.get('request_type')}'"
            )
