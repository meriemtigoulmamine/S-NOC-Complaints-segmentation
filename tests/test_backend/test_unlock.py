"""
Tests for ``routers.unlock``.

Covers:
* POST /api/accounts/unlock/ — unlock an account
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from models import SNOCAccount


def _create_locked_account(db_session, pos_code="82445082"):
    """Helper: insert a locked account directly."""
    account = SNOCAccount(
        pos_code=pos_code,
        pos_name="Kiosque Al Djazair",
        region="Alger",
        status="locked",
    )
    db_session.add(account)
    db_session.commit()
    return account


class TestUnlockAccount:
    """Tests for the unlock endpoint."""

    def test_success(self, client: TestClient, db_session):
        """Unlock a locked account."""
        _create_locked_account(db_session)

        payload = {"pos_code": "82445082", "region": "Alger"}
        response = client.post("/api/accounts/unlock/", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "unlocked" in data["message"].lower()

    def test_account_not_found(self, client: TestClient):
        """Unlock nonexistent account returns success=False."""
        payload = {"pos_code": "NONEXISTENT", "region": "Alger"}
        response = client.post("/api/accounts/unlock/", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False
        assert "not found" in data["message"].lower()

    def test_account_not_locked(self, client: TestClient, db_session):
        """Unlock an active (not locked) account returns success=False."""
        account = SNOCAccount(
            pos_code="82445082",
            pos_name="Kiosque",
            region="Alger",
            status="active",
        )
        db_session.add(account)
        db_session.commit()

        payload = {"pos_code": "82445082", "region": "Alger"}
        response = client.post("/api/accounts/unlock/", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False
        assert "not locked" in data["message"].lower()

    def test_missing_pos_code(self, client: TestClient):
        """Missing pos_code returns 422."""
        response = client.post(
            "/api/accounts/unlock/", json={"region": "Alger"}
        )
        assert response.status_code == 422

    def test_missing_region(self, client: TestClient):
        """Missing region returns 422."""
        response = client.post(
            "/api/accounts/unlock/", json={"pos_code": "82445082"}
        )
        assert response.status_code == 422
