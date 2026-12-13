"""
Tests for ``routers.accounts``.

Covers:
* GET  /api/accounts/       — list all accounts
* POST /api/accounts/       — create a new account
* GET  /api/accounts/{code} — get account by pos_code
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


# ============================================================================
# GET /api/accounts/
# ============================================================================


class TestListAccounts:
    """Tests for listing accounts."""

    def test_empty_list(self, client: TestClient):
        """Returns empty list when no accounts exist."""
        response = client.get("/api/accounts/")
        assert response.status_code == 200
        assert response.json() == []

    def test_returns_accounts_after_create(self, client: TestClient):
        """Lists accounts created via POST."""
        payload = {
            "pos_code": "82445082",
            "pos_name": "Kiosque Al Djazair",
            "region": "Alger",
            "phone": "055123456",
            "email": "test@example.com",
            "password": "secret123",
        }
        client.post("/api/accounts/", json=payload)

        response = client.get("/api/accounts/")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["pos_code"] == "82445082"
        assert data[0]["pos_name"] == "Kiosque Al Djazair"

    def test_multiple_accounts(self, client: TestClient):
        """Returns all accounts."""
        for i in range(3):
            client.post(
                "/api/accounts/",
                json={
                    "pos_code": f"POS{i:04d}",
                    "pos_name": f"POS {i}",
                    "region": "Alger",
                },
            )

        response = client.get("/api/accounts/")
        assert response.status_code == 200
        assert len(response.json()) == 3


# ============================================================================
# POST /api/accounts/
# ============================================================================


class TestCreateAccount:
    """Tests for creating accounts."""

    def test_create_minimal(self, client: TestClient):
        """Create with only required fields."""
        payload = {
            "pos_code": "82445082",
            "pos_name": "Kiosque Al Djazair",
            "region": "Alger",
        }
        response = client.post("/api/accounts/", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert data["pos_code"] == "82445082"
        assert data["status"] == "active"

    def test_create_with_optional_fields(self, client: TestClient):
        """Create with phone, email, and password."""
        payload = {
            "pos_code": "82445082",
            "pos_name": "Kiosque Al Djazair",
            "region": "Alger",
            "phone": "055123456",
            "email": "test@example.com",
            "password": "secret123",
        }
        response = client.post("/api/accounts/", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert data["phone"] == "055123456"
        assert data["email"] == "test@example.com"
        assert data["password_hash"] is not None

    def test_duplicate_pos_code_rejected(self, client: TestClient):
        """Cannot create two accounts with the same pos_code."""
        payload = {
            "pos_code": "82445082",
            "pos_name": "Kiosque Al Djazair",
            "region": "Alger",
        }
        response1 = client.post("/api/accounts/", json=payload)
        assert response1.status_code == 201

        response2 = client.post("/api/accounts/", json=payload)
        assert response2.status_code == 400
        assert "already exists" in response2.json()["detail"]

    def test_missing_required_field(self, client: TestClient):
        """Missing pos_code returns 422."""
        response = client.post(
            "/api/accounts/",
            json={"pos_name": "Test", "region": "Alger"},
        )
        assert response.status_code == 422

    def test_password_is_hashed(self, client: TestClient):
        """Password is stored as a hash, not plaintext."""
        payload = {
            "pos_code": "82445082",
            "pos_name": "Kiosque",
            "region": "Alger",
            "password": "mypassword",
        }
        response = client.post("/api/accounts/", json=payload)
        data = response.json()
        assert data["password_hash"] != "mypassword"
        # SHA-256 hex digest is exactly 64 characters
        assert len(data["password_hash"]) == 64  # SHA-256 hex digest


# ============================================================================
# GET /api/accounts/{pos_code}
# ============================================================================


class TestGetAccount:
    """Tests for getting a single account."""

    def test_get_existing(self, client: TestClient):
        """Returns account when pos_code exists."""
        payload = {
            "pos_code": "82445082",
            "pos_name": "Kiosque Al Djazair",
            "region": "Alger",
        }
        client.post("/api/accounts/", json=payload)

        response = client.get("/api/accounts/82445082")
        assert response.status_code == 200
        assert response.json()["pos_code"] == "82445082"

    def test_get_nonexistent(self, client: TestClient):
        """Returns 404 when pos_code not found."""
        response = client.get("/api/accounts/NONEXISTENT")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()
