"""
Shared fixtures for the SNOC LangGraph workflow test suite.

Every test automatically gets a mock for ``workflow.db.connection.get_connection``
so that no test accidentally hits the real PostgreSQL database.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from tests.fixtures.sample_emails import (
    COMPLETE_EMAIL,
    MINIMAL_EMAIL,
    PARENT_EMAIL,
)
from workflow.state import WorkflowState


# ============================================================================
# Auto-used fixtures — applied to every test
# ============================================================================


@pytest.fixture(autouse=True)
def _mock_get_connection() -> MagicMock:
    """Prevent real database access in every test.

    Mocks ``workflow.db.connection.get_connection`` to return a
    :class:`MagicMock` connection whose ``cursor()`` also returns a mock.
    Individual tests can inspect ``mock_conn.execute.call_args`` if they
    need to verify SQL was emitted.
    """
    mock_cursor = MagicMock()
    mock_cursor.fetchone.return_value = None
    mock_cursor.fetchall.return_value = []

    mock_conn = MagicMock()
    # Support 'with conn.cursor() as cur' on the mocked connection.
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    mock_conn.closed = False

    with (
        patch("workflow.db.connection.get_connection", return_value=mock_conn),
        patch("workflow.db.queries.get_connection", return_value=mock_conn),
        # create=True: patch the attribute even if it is not yet imported.
        patch("workflow.main.get_connection", return_value=mock_conn, create=True),
    ):
        yield mock_conn


# ============================================================================
# WorkflowState fixtures
# ============================================================================


@pytest.fixture
def base_state() -> WorkflowState:
    """Minimal :class:`WorkflowState` for a new / fresh request.

    All extraction fields are ``None``.  Useful for testing nodes that
    operate before extraction (whitelist, reply check, etc.).
    """
    return WorkflowState(
        email_id="test_email_001",
        workflow_id="wf_test_001",
        requester_email="animateur@djezzy.dz",
        subject="Compte bloqué",
        body="Merci de débloquer le pdv 82445082",
        raw_email='"dummy"',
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


@pytest.fixture
def reply_state(base_state: WorkflowState) -> WorkflowState:
    """State representing a reply email with ``reply_to`` set."""
    state = WorkflowState(**{**base_state, "reply_to": "parent_email_001"})
    return state


@pytest.fixture
def whitelisted_state(base_state: WorkflowState) -> WorkflowState:
    """State after whitelist check passed."""
    state = WorkflowState(
        **{**base_state, "whitelisted": True, "region": "Alger"}
    )
    return state


@pytest.fixture
def extracted_state(base_state: WorkflowState) -> WorkflowState:
    """State after LLM extraction populated the fields."""
    state = WorkflowState(
        **{
            **base_state,
            "request_type": "Unlock Account",
            "pos_code": "82445082",
            "pos_name": "Kiosque Al Djazair",
            "otp_number": None,
            "error_message": None,
            "status": "processing",
        }
    )
    return state


# ============================================================================
# Dict-style data fixtures (match what fetch_email returns)
# ============================================================================


@pytest.fixture
def minimal_email() -> dict[str, Any]:
    """Minimal email row dict (as returned by ``fetch_email``)."""
    return dict(MINIMAL_EMAIL)


@pytest.fixture
def complete_email() -> dict[str, Any]:
    """Fully populated email row dict."""
    return dict(COMPLETE_EMAIL)


@pytest.fixture
def parent_email() -> dict[str, Any]:
    """Parent email row (for reply-chain tests)."""
    return dict(PARENT_EMAIL)
