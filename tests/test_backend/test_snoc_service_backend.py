"""
Tests for ``services.snoc_service`` (backend / SQLAlchemy layer).

Covers:
* ``_hash_password``
* ``_generate_default_password``
* ``get_account_by_pos_code``
* ``create_account``
* ``log_operation``
* ``execute_vpn``
* ``unlock_account``
* ``update_otp``
* ``reset_password``
* ``create_escalation_alert``
"""

from __future__ import annotations

import hashlib
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from models import SNOCAccount, SNOCOperation
from services.snoc_service import (
    _generate_default_password,
    _hash_password,
    create_account,
    create_escalation_alert,
    execute_vpn,
    get_account_by_pos_code,
    log_operation,
    reset_password,
    unlock_account,
    update_otp,
)


# ============================================================================
# Helper functions
# ============================================================================


class TestHashPassword:
    """Tests for ``_hash_password``."""

    def test_returns_sha256_hex(self):
        # The hash must match a plain SHA-256 hex digest of the input
        result = _hash_password("mypassword")
        expected = hashlib.sha256("mypassword".encode()).hexdigest()
        assert result == expected

    def test_different_inputs_different_hashes(self):
        # Hash function must be deterministic and collision-free for these inputs
        assert _hash_password("a") != _hash_password("b")

    def test_empty_string(self):
        # Empty input has a well-defined SHA-256 digest
        result = _hash_password("")
        expected = hashlib.sha256(b"").hexdigest()
        assert result == expected


class TestGenerateDefaultPassword:
    """Tests for ``_generate_default_password``."""

    def test_contains_pos_code(self):
        # Format: Snoc{pos_code}@{random}
        result = _generate_default_password("82445082")
        assert "82445082" in result

    def test_starts_with_snoc(self):
        # Fixed "Snoc" prefix
        result = _generate_default_password("12345678")
        assert result.startswith("Snoc")

    def test_unique_each_call(self):
        # Random hex suffix should make repeated calls produce distinct passwords
        passwords = {_generate_default_password("82445082") for _ in range(20)}
        # At least 2 distinct passwords due to random hex
        assert len(passwords) > 1


# ============================================================================
# get_account_by_pos_code
# ============================================================================


class TestGetAccountByPosCode:
    """Tests for ``get_account_by_pos_code``."""

    def test_existing_account(self, db_session: Session):
        # Lookup by exact pos_code returns the stored account
        account = SNOCAccount(
            pos_code="82445082", pos_name="Test", region="Alger"
        )
        db_session.add(account)
        db_session.commit()

        result = get_account_by_pos_code(db_session, "82445082")
        assert result is not None
        assert result.pos_code == "82445082"

    def test_nonexistent_account(self, db_session: Session):
        # Unknown pos_code returns None
        result = get_account_by_pos_code(db_session, "NONEXISTENT")
        assert result is None


# ============================================================================
# create_account
# ============================================================================


class TestCreateAccount:
    """Tests for ``create_account``."""

    def test_creates_account(self, db_session: Session):
        # All provided fields are stored on the new account
        account = create_account(
            db_session, "82445082", "Kiosque", "Alger",
            phone="055123456", email="t@t.com", password="secret",
        )
        assert account.id is not None
        assert account.pos_code == "82445082"

    def test_password_is_hashed(self, db_session: Session):
        # Password is stored hashed, never in plaintext
        account = create_account(
            db_session, "82445082", "Kiosque", "Alger", password="secret",
        )
        assert account.password_hash == _hash_password("secret")
        assert account.password_hash != "secret"

    def test_optional_fields_default_none(self, db_session: Session):
        # Omitting optional fields leaves them NULL
        account = create_account(db_session, "82445082", "Kiosque", "Alger")
        assert account.phone is None
        assert account.email is None
        assert account.password_hash is None

    def test_stored_in_db(self, db_session: Session):
        # The account is persisted and retrievable afterwards
        create_account(db_session, "82445082", "Kiosque", "Alger")
        found = get_account_by_pos_code(db_session, "82445082")
        assert found is not None


# ============================================================================
# log_operation
# ============================================================================


class TestLogOperation:
    """Tests for ``log_operation``."""

    def test_creates_operation(self, db_session: Session):
        # A snoc_operations row is created with the given type/status/details
        account = create_account(
            db_session, "82445082", "Kiosque", "Alger"
        )
        op = log_operation(
            db_session, account.id, "vpn_create", "success",
            details={"region": "Alger"},
        )
        assert op.id is not None
        assert op.operation_type == "vpn_create"
        assert op.status == "success"

    def test_default_performed_by(self, db_session: Session):
        # performed_by defaults to "system" when not provided
        account = create_account(
            db_session, "82445082", "Kiosque", "Alger"
        )
        op = log_operation(db_session, account.id, "unlock", "success")
        assert op.performed_by == "system"


# ============================================================================
# execute_vpn
# ============================================================================


class TestExecuteVPN:
    """Tests for ``execute_vpn``."""

    def test_success(self, db_session: Session):
        # Valid input creates the account and returns success
        result = execute_vpn(
            db_session, "82445082", "Kiosque", "Alger",
        )
        assert result["success"] is True
        assert "82445082" in result["message"]

    def test_duplicate_pos_code(self, db_session: Session):
        # Second creation attempt for the same pos_code is rejected
        execute_vpn(db_session, "82445082", "Kiosque", "Alger")
        result = execute_vpn(db_session, "82445082", "Kiosque", "Alger")
        assert result["success"] is False
        assert "already exists" in result["message"]

    def test_creates_account_in_db(self, db_session: Session):
        # The account created by execute_vpn is queryable in the DB
        execute_vpn(db_session, "82445082", "Kiosque", "Alger")
        account = get_account_by_pos_code(db_session, "82445082")
        assert account is not None
        assert account.pos_name == "Kiosque"

    def test_logs_operation(self, db_session: Session):
        # A vpn_create audit entry is recorded for the new account
        execute_vpn(db_session, "82445082", "Kiosque", "Alger")
        account = get_account_by_pos_code(db_session, "82445082")
        ops = (
            db_session.query(SNOCOperation)
            .filter_by(account_id=account.id)
            .all()
        )
        assert len(ops) == 1
        assert ops[0].operation_type == "vpn_create"


# ============================================================================
# unlock_account
# ============================================================================


class TestUnlockAccountService:
    """Tests for ``unlock_account`` (service layer)."""

    def test_success(self, db_session: Session):
        # A locked account can be unlocked successfully
        account = create_account(
            db_session, "82445082", "Kiosque", "Alger"
        )
        account.status = "locked"
        db_session.commit()

        result = unlock_account(db_session, "82445082", "Alger")
        assert result["success"] is True
        assert "unlocked" in result["message"].lower()

    def test_account_not_found(self, db_session: Session):
        # Unknown pos_code returns success=False, not an exception
        result = unlock_account(db_session, "NONEXISTENT", "Alger")
        assert result["success"] is False
        assert "not found" in result["message"].lower()

    def test_not_locked(self, db_session: Session):
        # Unlocking an account that is not locked fails
        create_account(db_session, "82445082", "Kiosque", "Alger")
        result = unlock_account(db_session, "82445082", "Alger")
        assert result["success"] is False
        assert "not locked" in result["message"].lower()

    def test_status_changes_to_active(self, db_session: Session):
        # The account status is persisted as active after unlock
        account = create_account(
            db_session, "82445082", "Kiosque", "Alger"
        )
        account.status = "locked"
        db_session.commit()

        unlock_account(db_session, "82445082", "Alger")
        db_session.refresh(account)
        assert account.status == "active"


# ============================================================================
# update_otp
# ============================================================================


class TestUpdateOTPService:
    """Tests for ``update_otp`` (service layer)."""

    def test_success(self, db_session: Session):
        # Updating the OTP for an existing account succeeds
        create_account(db_session, "82445082", "Kiosque", "Alger")

        result = update_otp(db_session, "82445082", "055987654")
        assert result["success"] is True

    def test_account_not_found(self, db_session: Session):
        # Unknown pos_code returns success=False
        result = update_otp(db_session, "NONEXISTENT", "055987654")
        assert result["success"] is False

    def test_phone_updated(self, db_session: Session):
        # The new OTP number is persisted on the account's phone field
        account = create_account(
            db_session, "82445082", "Kiosque", "Alger", phone="055000000"
        )
        update_otp(db_session, "82445082", "055987654")
        db_session.refresh(account)
        assert account.phone == "055987654"


# ============================================================================
# reset_password
# ============================================================================


class TestResetPasswordService:
    """Tests for ``reset_password`` (service layer)."""

    def test_success(self, db_session: Session):
        # Reset succeeds and the message mentions the new password
        create_account(db_session, "82445082", "Kiosque", "Alger")

        result = reset_password(db_session, "82445082", "admin@t.com")
        assert result["success"] is True
        assert "password" in result["message"].lower()

    def test_account_not_found(self, db_session: Session):
        # Unknown pos_code returns success=False
        result = reset_password(db_session, "NONEXISTENT", "a@b.com")
        assert result["success"] is False

    def test_password_hash_changes(self, db_session: Session):
        # The stored hash is replaced by the hash of the new default password
        account = create_account(
            db_session, "82445082", "Kiosque", "Alger", password="old",
        )
        old_hash = account.password_hash

        reset_password(db_session, "82445082", "admin@t.com")
        db_session.refresh(account)
        assert account.password_hash != old_hash
        assert account.password_hash is not None


# ============================================================================
# create_escalation_alert
# ============================================================================


class TestCreateEscalationAlert:
    """Tests for ``create_escalation_alert``."""

    def test_success(self, db_session: Session):
        # Escalation alert is created without requiring an account
        result = create_escalation_alert(
            db_session, "email_001", "Sender not whitelisted",
        )
        assert result["success"] is True
        assert "escalation" in result["message"].lower()

    def test_creates_operation_log(self, db_session: Session):
        # An escalation operation row with status "escalated" is persisted
        create_escalation_alert(db_session, "email_001", "Too many replies")
        ops = db_session.query(SNOCOperation).all()
        assert len(ops) == 1
        assert ops[0].operation_type == "escalation"
        assert ops[0].status == "escalated"

    def test_links_to_account_when_pos_code_provided(self, db_session: Session):
        """When pos_code matches an account, account_id is set."""
        account = create_account(db_session, "82445082", "Kiosque", "Alger")

        result = create_escalation_alert(
            db_session, "email_001", "Too many replies", pos_code="82445082",
        )
        assert result["success"] is True

        ops = db_session.query(SNOCOperation).all()
        assert len(ops) == 1
        assert ops[0].account_id == account.id

    def test_no_account_when_pos_code_not_found(self, db_session: Session):
        """When pos_code doesn't match any account, account_id is None."""
        result = create_escalation_alert(
            db_session, "email_001", "Unknown POS", pos_code="NONEXISTENT",
        )
        assert result["success"] is True

        ops = db_session.query(SNOCOperation).all()
        assert ops[0].account_id is None

    def test_no_account_when_pos_code_not_provided(self, db_session: Session):
        """When pos_code is not provided, account_id is None."""
        result = create_escalation_alert(
            db_session, "email_001", "No POS code",
        )
        assert result["success"] is True

        ops = db_session.query(SNOCOperation).all()
        assert ops[0].account_id is None
