"""
SNOC Workflow — SNOC Service Client.

Provides ``SNOCService``, a lightweight HTTP client for the SNOC REST API.
The class exposes five business methods plus an escalation endpoint.

A module-level singleton ``snoc_client`` is created for convenience so that
nodes can import and use it directly.

Architecture reference:
    "SNOC Service (Mock) — A mock implementation of the SNOC platform.
    It provides business APIs for request execution (VPN, OTP, password
    reset, account unlock) and receives escalation alerts."
"""

from __future__ import annotations

from typing import Any, Optional

import requests
from requests.exceptions import RequestException as _RequestException

from workflow.config.settings import SNOC_API_KEY, SNOC_BASE_URL
from workflow.logging.logger import get_logger

logger = get_logger(__name__)

# 30s cap so a hung SNOC backend cannot stall the workflow indefinitely.
_DEFAULT_TIMEOUT = 30


class SNOCService:
    """HTTP client for the SNOC platform REST API.

    Args:
        base_url: Root URL of the SNOC API (trailing slash stripped).
    """

    def __init__(self, base_url: str | None = None) -> None:
        self.base_url = (base_url or SNOC_BASE_URL).rstrip("/")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _headers(self) -> dict[str, str]:
        """Build the common HTTP headers for every request."""
        # Bearer auth; the `or ''` guard keeps the header well-formed when SNOC_API_KEY is unset.
        headers: dict[str, str] = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {SNOC_API_KEY or ''}",
        }
        return headers

    def _post(
        self,
        endpoint: str,
        payload: dict[str, Any],
        timeout: int = _DEFAULT_TIMEOUT,
    ) -> dict[str, Any]:
        """POST *payload* to ``{base_url}{endpoint}``.

        Catches all ``requests.RequestException`` subclasses so the caller
        never has to deal with network-level errors.

        Args:
            endpoint: URL path (e.g. ``/api/vpn``).
            payload:  JSON-serialisable body.
            timeout:  Request timeout in seconds.

        Returns:
            The parsed JSON response dict, or a ``{"success": False, ...}``
            dict on error.
        """
        url = f"{self.base_url}{endpoint}"
        try:
            resp = requests.post(
                url,
                json=payload,
                headers=self._headers(),
                timeout=timeout,
            )
        # Never-raise contract: network failures become a failure dict; ticket_id is
        # included because escalation callers read it.
        except _RequestException as exc:
            logger.error("SNOC request to %s failed: %s", url, exc)
            return {"success": False, "message": str(exc), "ticket_id": None}

        # Non-2xx: pass the backend's JSON body through unchanged when decodable
        # (preserves its success/message/ticket_id fields).
        if not resp.ok:
            logger.warning(
                "SNOC request to %s returned %d: %s",
                url,
                resp.status_code,
                resp.text,
            )
            try:
                return resp.json()
            except Exception:
                # Error body is not JSON: synthesize a minimal failure dict.
                return {
                    "success": False,
                    "message": f"HTTP {resp.status_code}",
                }

        # 2xx but body is not JSON: degrade to a failure dict instead of raising.
        try:
            return resp.json()
        except Exception as exc:
            logger.error("SNOC response decode error from %s: %s", url, exc)
            return {"success": False, "message": f"Invalid response: {exc}"}

    # ------------------------------------------------------------------
    # Business methods
    # ------------------------------------------------------------------

    def create_vpn(
        self,
        pos_code: str,
        pos_name: str,
        region: str,
        phone: str | None = None,
        email: str | None = None,
    ) -> dict[str, Any]:
        """Request VPN access creation for a POS.

        POST ``/api/accounts/vpn/`` with ``pos_code``, ``pos_name``, ``region``.
        """
        return self._post("/api/accounts/vpn/", {
            "pos_code": pos_code,
            "pos_name": pos_name,
            "region": region,
            "phone": phone,
            "email": email,
        })

    def update_otp(
        self,
        pos_code: str,
        otp_number: str,
    ) -> dict[str, Any]:
        """Update the OTP phone number for a POS.

        POST ``/api/accounts/otp/`` with ``pos_code`` and ``otp_number``.
        """
        return self._post("/api/accounts/otp/", {
            "pos_code": pos_code,
            "otp_number": otp_number,
        })

    def reset_password(self, pos_code: str, email: str = "") -> dict[str, Any]:
        """Trigger a password reset for the given POS.

        POST ``/api/accounts/password/`` with ``pos_code`` and ``email``.
        """
        return self._post("/api/accounts/password/", {
            "pos_code": pos_code,
            "email": email,
        })

    def unlock_account(self, pos_code: str, region: str = "") -> dict[str, Any]:
        """Request account unlock for the given POS.

        POST ``/api/accounts/unlock/`` with ``pos_code`` and ``region``.
        """
        return self._post("/api/accounts/unlock/", {
            "pos_code": pos_code,
            "region": region,
        })

    def create_escalation(
        self,
        email_id: str,
        reason: str,
        pos_code: str | None = None,
    ) -> dict[str, Any]:
        """Create an escalation ticket in the SNOC platform.

        POST ``/api/accounts/escalate/`` with ``email_id``, ``reason``, ``pos_code``.
        """
        return self._post("/api/accounts/escalate/", {
            "email_id": email_id,
            "reason": reason,
            "pos_code": pos_code,
        })


# Module-level singleton — used directly by node implementations.
snoc_client: SNOCService = SNOCService()
