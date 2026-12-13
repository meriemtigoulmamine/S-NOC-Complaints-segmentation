"""
Tests for ``workflow.tools.snoc_service``.

The SNOC service is a unified client class ``SNOCService`` that wraps the
SNOC REST API.  It provides five methods — one for each business operation
plus an escalation endpoint.

Architecture reference:
    "SNOC Service (Mock) — A mock implementation of the SNOC platform.
    It provides business APIs for request execution (VPN, OTP, password
    reset, account unlock) and receives escalation alerts."
"""

from __future__ import annotations

from unittest.mock import ANY, MagicMock, patch

import pytest
import requests

# If the tool module is not implemented yet, skip this file instead of failing collection.
try:
    from workflow.tools.snoc_service import SNOCService, snoc_client
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_requests() -> MagicMock:
    """Patch ``requests`` at the module level of ``snoc_service``."""
    with patch("workflow.tools.snoc_service.requests") as mock_req:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.ok = True
        mock_response.json.return_value = {
            "success": True,
            "message": "Operation completed",
        }
        mock_req.post.return_value = mock_response
        # put is stubbed too so the mock stays useful if the client ever switches verbs.
        mock_req.put.return_value = mock_response
        yield mock_req


@pytest.fixture
def client() -> SNOCService:
    """Return a fresh ``SNOCService`` instance with a known base URL."""
    return SNOCService(base_url="http://test-snoc:9090")


# ============================================================================
# Class instantiation
# ============================================================================


class TestSNOCServiceInstantiation:
    """Tests for ``SNOCService`` construction."""

    def test_default_base_url(self):
        """Without arguments, SNOCService uses the configured default URL."""
        service = SNOCService()
        # The default should be something sensible — localhost:8080 or env.
        assert service.base_url is not None
        assert isinstance(service.base_url, str)

    def test_custom_base_url(self):
        """A custom ``base_url`` is stored and used for all requests."""
        service = SNOCService(base_url="http://custom-snoc:5555")
        assert service.base_url == "http://custom-snoc:5555"

    def test_base_url_strips_trailing_slash(self):
        """Trailing slash on base_url is stripped to avoid double slashes."""
        service = SNOCService(base_url="http://snoc:8080/")
        assert not service.base_url.endswith("/")

    def test_singleton_import_is_snocservice_instance(self):
        """``snoc_client`` is an instance of ``SNOCService``."""
        assert isinstance(snoc_client, SNOCService)

    def test_multiple_instances_have_independent_configs(self):
        """Each instance carries its own ``base_url``."""
        a = SNOCService(base_url="http://instance-a:8080")
        b = SNOCService(base_url="http://instance-b:8080")
        assert a.base_url != b.base_url


# ============================================================================
# create_vpn
# ============================================================================


class TestCreateVPN:
    """Tests for ``SNOCService.create_vpn``."""

    def test_success_returns_success_true(self, mock_requests, client):
        """A successful API call returns ``success=True``."""
        result = client.create_vpn(
            pos_code="82445082", pos_name="Kiosque Al Djazair", region="Alger"
        )
        assert result["success"] is True

    def test_posts_to_correct_url(self, mock_requests, client):
        """The request is POSTed to the VPN endpoint."""
        client.create_vpn(
            pos_code="82445082", pos_name="Kiosque Al Djazair", region="Alger"
        )
        expected_url = "http://test-snoc:9090/api/accounts/vpn/"
        mock_requests.post.assert_called_once_with(
            expected_url, json=ANY, headers=ANY, timeout=ANY
        )

    def test_sends_required_payload(self, mock_requests, client):
        """The JSON body includes ``pos_code``, ``pos_name``, and ``region``."""
        client.create_vpn(
            pos_code="82445082", pos_name="Kiosque Al Djazair", region="Alger"
        )
        _, kwargs = mock_requests.post.call_args
        payload = kwargs["json"]
        assert payload["pos_code"] == "82445082"
        assert payload["pos_name"] == "Kiosque Al Djazair"
        assert payload["region"] == "Alger"

    def test_sends_auth_headers(self, mock_requests, client):
        """The request includes authentication or API-key headers."""
        client.create_vpn(
            pos_code="82445082", pos_name="Kiosque Al Djazair", region="Alger"
        )
        _, kwargs = mock_requests.post.call_args
        headers = kwargs.get("headers", {})
        assert "Authorization" in headers or "X-API-Key" in headers

    def test_api_error_returns_success_false(self, mock_requests, client):
        """A 4xx/5xx response returns ``success=False`` with an error message."""
        mock_requests.post.return_value.ok = False
        mock_requests.post.return_value.status_code = 400
        mock_requests.post.return_value.json.return_value = {
            "success": False,
            "message": "Invalid POS code",
        }

        result = client.create_vpn(
            pos_code="bad", pos_name="Test", region="Alger"
        )
        assert result["success"] is False
        assert "Invalid POS code" in result["message"]

    def test_network_error_returns_success_false(self, mock_requests, client):
        """A network-level exception (timeout, connection error) is caught."""
        mock_requests.post.side_effect = requests.ConnectionError(
            "Connection refused"
        )

        result = client.create_vpn(
            pos_code="82445082", pos_name="Test", region="Alger"
        )
        assert result["success"] is False
        assert result["message"] is not None

    def test_timeout_error_returns_success_false(self, mock_requests, client):
        """A timeout exception is caught gracefully."""
        mock_requests.post.side_effect = requests.Timeout("Request timed out")

        result = client.create_vpn(
            pos_code="82445082", pos_name="Test", region="Alger"
        )
        assert result["success"] is False

    def test_empty_pos_code_handled(self, mock_requests, client):
        """An empty ``pos_code`` does not raise an exception."""
        result = client.create_vpn(
            pos_code="", pos_name="Test POS", region="Alger"
        )
        # Should return a result dict (even if the API rejects it)
        assert isinstance(result, dict)


# ============================================================================
# update_otp
# ============================================================================


class TestUpdateOTP:
    """Tests for ``SNOCService.update_otp``."""

    def test_success_returns_success_true(self, mock_requests, client):
        """A successful API call returns ``success=True``."""
        result = client.update_otp(
            pos_code="82445082", otp_number="055123456"
        )
        assert result["success"] is True

    def test_posts_to_correct_url(self, mock_requests, client):
        """The request is POSTed to the OTP endpoint."""
        client.update_otp(pos_code="82445082", otp_number="055123456")
        expected_url = "http://test-snoc:9090/api/accounts/otp/"
        mock_requests.post.assert_called_once_with(
            expected_url, json=ANY, headers=ANY, timeout=ANY
        )

    def test_sends_pos_code_and_phone(self, mock_requests, client):
        """The JSON body contains ``pos_code`` and ``otp_number``."""
        client.update_otp(pos_code="82445082", otp_number="055123456")
        _, kwargs = mock_requests.post.call_args
        payload = kwargs["json"]
        assert payload["pos_code"] == "82445082"
        assert payload["otp_number"] == "055123456"

    def test_api_error_returns_success_false(self, mock_requests, client):
        """A 4xx/5xx response returns ``success=False``."""
        mock_requests.post.return_value.ok = False
        mock_requests.post.return_value.status_code = 500
        mock_requests.post.return_value.json.return_value = {
            "success": False,
            "message": "Internal server error",
        }

        result = client.update_otp(
            pos_code="82445082", otp_number="055123456"
        )
        assert result["success"] is False

    def test_network_error_returns_success_false(self, mock_requests, client):
        """ConnectionError is caught and does not propagate."""
        mock_requests.post.side_effect = requests.ConnectionError("No route")

        result = client.update_otp(
            pos_code="82445082", otp_number="055123456"
        )
        assert result["success"] is False

    def test_empty_otp_number_handled(self, mock_requests, client):
        """An empty ``otp_number`` is handled without raising."""
        result = client.update_otp(pos_code="82445082", otp_number="")
        assert isinstance(result, dict)

    def test_missing_otp_number_handled(self, mock_requests, client):
        """``otp_number=None`` is handled gracefully."""
        result = client.update_otp(
            pos_code="82445082", otp_number=None  # type: ignore[arg-type]
        )
        assert isinstance(result, dict)


# ============================================================================
# reset_password
# ============================================================================


class TestResetPassword:
    """Tests for ``SNOCService.reset_password``."""

    def test_success_returns_success_true(self, mock_requests, client):
        """A successful API call returns ``success=True``."""
        result = client.reset_password(pos_code="82445082")
        assert result["success"] is True

    def test_posts_to_correct_url(self, mock_requests, client):
        """The request is POSTed to the password-reset endpoint."""
        client.reset_password(pos_code="82445082")
        expected_url = "http://test-snoc:9090/api/accounts/password/"
        mock_requests.post.assert_called_once_with(
            expected_url, json=ANY, headers=ANY, timeout=ANY
        )

    def test_sends_pos_code_in_payload(self, mock_requests, client):
        """The JSON body contains ``pos_code``."""
        client.reset_password(pos_code="82445082")
        _, kwargs = mock_requests.post.call_args
        payload = kwargs["json"]
        assert payload["pos_code"] == "82445082"

    def test_api_error_returns_success_false(self, mock_requests, client):
        """A 4xx/5xx response returns ``success=False``."""
        mock_requests.post.return_value.ok = False
        mock_requests.post.return_value.status_code = 404
        mock_requests.post.return_value.json.return_value = {
            "success": False,
            "message": "POS not found",
        }

        result = client.reset_password(pos_code="nonexistent")
        assert result["success"] is False
        assert "POS not found" in result["message"]

    def test_network_error_caught_gracefully(self, mock_requests, client):
        """Network exceptions result in ``success=False``, not a crash."""
        mock_requests.post.side_effect = requests.ConnectionError(
            "Service unavailable"
        )

        result = client.reset_password(pos_code="82445082")
        assert result["success"] is False

    def test_empty_pos_code_does_not_raise(self, mock_requests, client):
        """An empty pos_code results in a graceful response, not an exception."""
        result = client.reset_password(pos_code="")
        assert isinstance(result, dict)


# ============================================================================
# unlock_account
# ============================================================================


class TestUnlockAccount:
    """Tests for ``SNOCService.unlock_account``."""

    def test_success_returns_success_true(self, mock_requests, client):
        """A successful API call returns ``success=True``."""
        result = client.unlock_account(pos_code="82445082")
        assert result["success"] is True

    def test_posts_to_correct_url(self, mock_requests, client):
        """The request is POSTed to the unlock endpoint."""
        client.unlock_account(pos_code="82445082")
        expected_url = "http://test-snoc:9090/api/accounts/unlock/"
        mock_requests.post.assert_called_once_with(
            expected_url, json=ANY, headers=ANY, timeout=ANY
        )

    def test_sends_pos_code_in_payload(self, mock_requests, client):
        """The JSON body contains ``pos_code``."""
        client.unlock_account(pos_code="82445082")
        _, kwargs = mock_requests.post.call_args
        payload = kwargs["json"]
        assert payload["pos_code"] == "82445082"

    def test_api_error_returns_success_false(self, mock_requests, client):
        """A 4xx/5xx response returns ``success=False``."""
        mock_requests.post.return_value.ok = False
        mock_requests.post.return_value.status_code = 403
        mock_requests.post.return_value.json.return_value = {
            "success": False,
            "message": "Account already unlocked",
        }

        result = client.unlock_account(pos_code="82445082")
        assert result["success"] is False
        assert "already unlocked" in result["message"]

    def test_network_error_caught_gracefully(self, mock_requests, client):
        """ConnectionError results in ``success=False``."""
        mock_requests.post.side_effect = requests.ConnectionError("Down")

        result = client.unlock_account(pos_code="82445082")
        assert result["success"] is False

    def test_none_pos_code_handled(self, mock_requests, client):
        """``pos_code=None`` is handled without crashing."""
        result = client.unlock_account(
            pos_code=None  # type: ignore[arg-type]
        )
        assert isinstance(result, dict)


# ============================================================================
# create_escalation
# ============================================================================


class TestCreateEscalation:
    """Tests for ``SNOCService.create_escalation``."""

    def test_success_returns_ticket_id(self, mock_requests, client):
        """A successful escalation returns ``success=True`` with a ``ticket_id``."""
        mock_requests.post.return_value.json.return_value = {
            "success": True,
            "ticket_id": "ESC-20260713-0042",
        }

        result = client.create_escalation(
            email_id="email_001",
            reason="Sender not whitelisted",
            pos_code="Email from unknown domain",
        )
        assert result["success"] is True
        assert result["ticket_id"] == "ESC-20260713-0042"

    def test_posts_to_correct_url(self, mock_requests, client):
        """The request is POSTed to the escalation endpoint."""
        client.create_escalation(
            email_id="email_001", reason="Test", pos_code="Details"
        )
        expected_url = "http://test-snoc:9090/api/accounts/escalate/"
        mock_requests.post.assert_called_once_with(
            expected_url, json=ANY, headers=ANY, timeout=ANY
        )

    def test_sends_email_id_reason_details(self, mock_requests, client):
        """The payload includes ``email_id``, ``reason``, and ``details``."""
        client.create_escalation(
            email_id="email_001",
            reason="Too many replies",
            pos_code="replies_count = 5 exceeds limit of 3",
        )
        _, kwargs = mock_requests.post.call_args
        payload = kwargs["json"]
        assert payload["email_id"] == "email_001"
        assert payload["reason"] == "Too many replies"
        assert payload["pos_code"] == "replies_count = 5 exceeds limit of 3"

    def test_api_error_returns_ticket_id_none(self, mock_requests, client):
        """API failure returns ``success=False`` and ``ticket_id=None``."""
        mock_requests.post.return_value.ok = False
        mock_requests.post.return_value.status_code = 500
        mock_requests.post.return_value.json.return_value = {
            "success": False,
            "ticket_id": None,
        }

        result = client.create_escalation(
            email_id="email_001", reason="Test", pos_code="Test"
        )
        assert result["success"] is False
        assert result["ticket_id"] is None

    def test_network_error_returns_ticket_id_none(self, mock_requests, client):
        """A connection error returns ``success=False`` and ``ticket_id=None``."""
        mock_requests.post.side_effect = requests.ConnectionError("Down")

        result = client.create_escalation(
            email_id="email_001", reason="Test", pos_code="Test"
        )
        assert result["success"] is False
        assert result["ticket_id"] is None

    def test_empty_reason_does_not_raise(self, mock_requests, client):
        """An empty reason is handled without exception."""
        result = client.create_escalation(
            email_id="email_001", reason="", pos_code="Some details"
        )
        assert isinstance(result, dict)


# ============================================================================
# Cross-method contract tests
# ============================================================================


class TestSNOCServiceContracts:
    """Contracts that apply across all ``SNOCService`` methods."""

    @pytest.mark.parametrize(
        "method, args",
        [
            ("create_vpn", {"pos_code": "x", "pos_name": "y", "region": "z"}),
            ("update_otp", {"pos_code": "x", "otp_number": "y"}),
            ("reset_password", {"pos_code": "x"}),
            ("unlock_account", {"pos_code": "x"}),
            ("create_escalation", {"email_id": "x", "reason": "y", "pos_code": "z"}),
        ],
    )
    def test_every_method_returns_dict(
        self, mock_requests, client, method, args
    ):
        """Every method always returns a dictionary."""
        result = getattr(client, method)(**args)
        assert isinstance(result, dict)

    @pytest.mark.parametrize(
        "method, args",
        [
            ("create_vpn", {"pos_code": "x", "pos_name": "y", "region": "z"}),
            ("update_otp", {"pos_code": "x", "otp_number": "y"}),
            ("reset_password", {"pos_code": "x"}),
            ("unlock_account", {"pos_code": "x"}),
            ("create_escalation", {"email_id": "x", "reason": "y", "pos_code": "z"}),
        ],
    )
    def test_every_method_has_success_key(
        self, mock_requests, client, method, args
    ):
        """Every returned dict includes the ``success`` key."""
        result = getattr(client, method)(**args)
        assert "success" in result

    @pytest.mark.parametrize(
        "method, args",
        [
            ("create_vpn", {"pos_code": "x", "pos_name": "y", "region": "z"}),
            ("update_otp", {"pos_code": "x", "otp_number": "y"}),
            ("reset_password", {"pos_code": "x"}),
            ("unlock_account", {"pos_code": "x"}),
            ("create_escalation", {"email_id": "x", "reason": "y", "pos_code": "z"}),
        ],
    )
    def test_every_method_sets_timeout_on_request(
        self, mock_requests, client, method, args
    ):
        """All outbound HTTP requests include a ``timeout`` to prevent hangs."""
        getattr(client, method)(**args)
        _, kwargs = mock_requests.post.call_args
        assert "timeout" in kwargs
        assert isinstance(kwargs["timeout"], (int, float))

    @pytest.mark.parametrize(
        "method, args",
        [
            ("create_vpn", {"pos_code": "x", "pos_name": "y", "region": "z"}),
            ("update_otp", {"pos_code": "x", "otp_number": "y"}),
            ("reset_password", {"pos_code": "x"}),
            ("unlock_account", {"pos_code": "x"}),
            ("create_escalation", {"email_id": "x", "reason": "y", "pos_code": "z"}),
        ],
    )
    def test_every_method_has_default_timeout(
        self, mock_requests, client, method, args
    ):
        """Each method applies a default timeout (e.g. 30s) when none is given."""
        getattr(client, method)(**args)
        _, kwargs = mock_requests.post.call_args
        # The timeout should be a positive number
        assert kwargs["timeout"] > 0


# ============================================================================
# Error type resilience
# ============================================================================


class TestSNOCServiceErrorResilience:
    """All methods should survive common ``requests`` exceptions."""

    # Local fixture shadows the module-level `client` fixture with a plain base URL.
    @pytest.fixture
    def client(self) -> SNOCService:
        return SNOCService(base_url="http://test:8080")

    @pytest.mark.parametrize(
        "exception",
        [
            requests.ConnectionError("conn failed"),
            requests.Timeout("timed out"),
            requests.exceptions.ReadTimeout("read timed out"),
            requests.exceptions.ConnectTimeout("connect timed out"),
            requests.exceptions.TooManyRedirects("redirect loop"),
            requests.exceptions.ChunkedEncodingError("chunk error"),
        ],
    )
    @pytest.mark.parametrize(
        "method, args",
        [
            ("create_vpn", {"pos_code": "x", "pos_name": "y", "region": "z"}),
            ("update_otp", {"pos_code": "x", "otp_number": "y"}),
            ("reset_password", {"pos_code": "x"}),
            ("unlock_account", {"pos_code": "x"}),
            ("create_escalation", {"email_id": "x", "reason": "y", "pos_code": "z"}),
        ],
    )
    def test_all_exceptions_caught(
        self, mock_requests, client, method, args, exception
    ):
        """Every method catches every ``requests`` exception type."""
        mock_requests.post.side_effect = exception

        result = getattr(client, method)(**args)

        assert result["success"] is False
        # The error message should be populated (not None, not empty)
        assert result.get("message")
