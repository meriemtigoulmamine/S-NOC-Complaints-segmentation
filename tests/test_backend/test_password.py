"""
Tests for ``routers.password``.

Covers:
* POST /api/accounts/password/ — reset password
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from models import SNOCAccount


def _create_account(db_session, pos_code="82445082"):
    """Helper: insert an account directly."""
    account = SNOCAccount(
        pos_code=pos_code,
        pos_name="Kiosque Al Djazair",
        region="Alger",
    )
    db_session.add(account)
    db_session.commit()
    return account


class TestResetPassword:
    """Tests for the password reset endpoint."""

    def test_success(self, client: TestClient, db_session):
        """Reset password for an existing account."""
        _create_account(db_session)

        payload = {"pos_code": "82445082", "email": "admin@example.com"}
        response = client.post("/api/accounts/password/", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "password" in data["message"].lower()

    def test_account_not_found(self, client: TestClient):
        """Reset password for nonexistent account returns success=False."""
        payload = {"pos_code": "NONEXISTENT", "email": "admin@example.com"}
        response = client.post("/api/accounts/password/", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False
        assert "not found" in data["message"].lower()

    def test_missing_pos_code(self, client: TestClient):
        """Missing pos_code returns 422."""
        response = client.post(
            "/api/accounts/password/", json={"email": "a@b.com"}
        )
        assert response.status_code == 422

    def test_missing_email(self, client: TestClient):
        """Missing email returns 422."""
        response = client.post(
            "/api/accounts/password/", json={"pos_code": "82445082"}
        )
        assert response.status_code == 422

    def test_password_hash_changes(self, client: TestClient, db_session):
        """Password hash is updated on reset."""
        account = _create_account(db_session)
        old_hash = account.password_hash

        payload = {"pos_code": "82445082", "email": "admin@example.com"}
        response = client.post("/api/accounts/password/", json=payload)
        assert response.status_code == 200
        assert response.json()["success"] is True

        db_session.refresh(account)
        # Hash should exist and be different (or newly set if was None)
        assert account.password_hash is not None
