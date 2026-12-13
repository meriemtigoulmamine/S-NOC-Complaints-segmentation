"""
Tests for ``routers.escalate``.

Covers:
* POST /api/accounts/escalate/ — create escalation alert
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


class TestEscalate:
    """Tests for the escalation endpoint."""

    def test_success(self, client: TestClient):
        """Successfully create an escalation."""
        payload = {
            "email_id": "msg_001",
            "reason": "Sender not whitelisted",
        }
        response = client.post("/api/accounts/escalate/", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "escalation" in data["message"].lower()

    def test_with_pos_code(self, client: TestClient):
        """Escalation linked to an existing account."""
        # Create account first
        client.post("/api/accounts/", json={
            "pos_code": "82445082",
            "pos_name": "Kiosque",
            "region": "Alger",
        })

        payload = {
            "email_id": "msg_002",
            "reason": "Cannot process automatically",
            "pos_code": "82445082",
        }
        response = client.post("/api/accounts/escalate/", json=payload)
        assert response.status_code == 200
        assert response.json()["success"] is True

    def test_missing_email_id(self, client: TestClient):
        """Missing email_id returns 422."""
        response = client.post(
            "/api/accounts/escalate/",
            json={"reason": "test"},
        )
        assert response.status_code == 422

    def test_missing_reason(self, client: TestClient):
        """Missing reason returns 422."""
        response = client.post(
            "/api/accounts/escalate/",
            json={"email_id": "msg_003"},
        )
        assert response.status_code == 422
