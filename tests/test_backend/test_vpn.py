"""
Tests for ``routers.vpn``.

Covers:
* POST /api/accounts/vpn/ — create VPN account
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


class TestCreateVPN:
    """Tests for the VPN creation endpoint."""

    def test_success(self, client: TestClient):
        """Successfully create a VPN account."""
        payload = {
            "pos_code": "82445082",
            "pos_name": "Kiosque Al Djazair",
            "region": "Alger",
        }
        response = client.post("/api/accounts/vpn/", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "82445082" in data["message"]

    def test_duplicate_pos_code(self, client: TestClient):
        """Creating VPN for existing pos_code returns success=False."""
        payload = {
            "pos_code": "82445082",
            "pos_name": "Kiosque Al Djazair",
            "region": "Alger",
        }
        client.post("/api/accounts/vpn/", json=payload)

        response = client.post("/api/accounts/vpn/", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False
        assert "already exists" in data["message"]

    def test_with_optional_fields(self, client: TestClient):
        """Create with phone and email."""
        payload = {
            "pos_code": "82445082",
            "pos_name": "Kiosque Al Djazair",
            "region": "Alger",
            "phone": "055123456",
            "email": "test@example.com",
        }
        response = client.post("/api/accounts/vpn/", json=payload)
        assert response.status_code == 200
        assert response.json()["success"] is True

    def test_missing_pos_code(self, client: TestClient):
        """Missing pos_code returns 422."""
        response = client.post(
            "/api/accounts/vpn/",
            json={"pos_name": "Test", "region": "Alger"},
        )
        assert response.status_code == 422

    def test_missing_region(self, client: TestClient):
        """Missing region returns 422."""
        response = client.post(
            "/api/accounts/vpn/",
            json={"pos_code": "82445082", "pos_name": "Test"},
        )
        assert response.status_code == 422

    def test_empty_pos_code(self, client: TestClient):
        """Empty pos_code is rejected."""
        payload = {
            "pos_code": "",
            "pos_name": "Kiosque",
            "region": "Alger",
        }
        # Empty string passes Pydantic (it is present) but fails the service-level
        # validation, which is reported as HTTP 200 with success=False
        response = client.post("/api/accounts/vpn/", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False
        assert "pos code" in data["message"].lower()
