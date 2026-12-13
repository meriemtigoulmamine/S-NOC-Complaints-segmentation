"""
Tests for ``routers.otp``.

Covers:
* POST /api/accounts/otp/ — update OTP / phone number
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from models import SNOCAccount


def _create_account(db_session, pos_code="82445082", phone=None):
    """Helper: insert an account directly."""
    account = SNOCAccount(
        pos_code=pos_code,
        pos_name="Kiosque Al Djazair",
        region="Alger",
        phone=phone,
    )
    db_session.add(account)
    db_session.commit()
    return account


class TestUpdateOTP:
    """Tests for the OTP update endpoint."""

    def test_success(self, client: TestClient, db_session):
        """Update OTP for an existing account."""
        _create_account(db_session)

        payload = {"pos_code": "82445082", "otp_number": "055987654"}
        response = client.post("/api/accounts/otp/", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "otp" in data["message"].lower()

    def test_account_not_found(self, client: TestClient):
        """Update OTP for nonexistent account returns success=False."""
        payload = {"pos_code": "NONEXISTENT", "otp_number": "055987654"}
        response = client.post("/api/accounts/otp/", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False
        assert "not found" in data["message"].lower()

    def test_missing_pos_code(self, client: TestClient):
        """Missing pos_code returns 422."""
        response = client.post(
            "/api/accounts/otp/", json={"otp_number": "055987654"}
        )
        assert response.status_code == 422

    def test_missing_otp_number(self, client: TestClient):
        """Missing otp_number returns 422."""
        response = client.post(
            "/api/accounts/otp/", json={"pos_code": "82445082"}
        )
        assert response.status_code == 422

    def test_empty_otp_number(self, client: TestClient, db_session):
        """Empty otp_number is accepted (service decides validation)."""
        _create_account(db_session)

        # The service performs no OTP format check; an empty value is stored as-is
        payload = {"pos_code": "82445082", "otp_number": ""}
        response = client.post("/api/accounts/otp/", json=payload)
        assert response.status_code == 200
        assert response.json()["success"] is True
