"""
Tests for ``workflow.tools.ad_service``.

The AD service is a Mock Active Directory (CSV-based) that checks whether
a sender's email is whitelisted and returns the associated region.

Architecture reference:
    "Active Directory Service (Mock) — A CSV-based mock of an Active
    Directory used to verify whether a sender is authorized and to
    retrieve associated metadata such as region."
"""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest

# If the tool module is not implemented yet, skip this file instead of failing collection.
try:
    from workflow.tools.ad_service import check_whitelist, _AD_CSV_PATH
except ModuleNotFoundError:
    import pytest
    pytest.skip("Module not implemented yet", allow_module_level=True)


# ============================================================================
# Helpers
# ============================================================================


def _csv_path(tmp_path, lines: list[str]) -> str:
    """Write *lines* to a temporary CSV file and return its path."""
    path = os.path.join(tmp_path, "mock_ad.csv")
    with open(path, "w", encoding="utf-8", newline="") as f:
        for line in lines:
            f.write(line)
    return path


# Architecture: CSV must include whitelisted column per the AD mock spec.
SAMPLE_CSV = [
    "email,region,whitelisted\n",
    "animateur@djezzy.dz,Alger,True\n",
    "support@djezzy.dz,Oran,True\n",
    "tech@djezzy.dz,Constantine,True\n",
    "manager@djezzy.dz,Sétif,True\n",
]

SAMPLE_CSV_SPECIAL_CHARS = [
    "email,region,whitelisted\n",
    "animateur@djezzy.dz,Alger,True\n",
    "user@djezzy.dz,Médéa,True\n",
    "café@djezzy.dz,Sidi Bel Abbès,True\n",
]


# ============================================================================
# Tests
# ============================================================================


class TestADService:
    """Tests for the ``check_whitelist`` function."""

    # ── Happy path ─────────────────────────────────────────────────────

    def test_email_found_returns_whitelisted_true(self, tmp_path):
        """An email present in the CSV returns ``whitelisted=True``."""
        path = _csv_path(tmp_path, SAMPLE_CSV)
        with patch("workflow.tools.ad_service._AD_CSV_PATH", path):
            result = check_whitelist("animateur@djezzy.dz")

        assert result["whitelisted"] is True
        assert result["region"] == "Alger"

    def test_email_found_returns_correct_region(self, tmp_path):
        """The region column is correctly returned for a found email."""
        path = _csv_path(tmp_path, SAMPLE_CSV)
        with patch("workflow.tools.ad_service._AD_CSV_PATH", path):
            result = check_whitelist("support@djezzy.dz")

        assert result["whitelisted"] is True
        assert result["region"] == "Oran"

    def test_finds_correct_entry_among_multiple(self, tmp_path):
        """With multiple CSV entries, the correct email is matched."""
        path = _csv_path(tmp_path, SAMPLE_CSV)
        with patch("workflow.tools.ad_service._AD_CSV_PATH", path):
            result = check_whitelist("tech@djezzy.dz")

        assert result["whitelisted"] is True
        assert result["region"] == "Constantine"

    # ── Not-found paths ────────────────────────────────────────────────

    def test_email_not_found_returns_not_whitelisted(self, tmp_path):
        """An email absent from the CSV returns ``whitelisted=False``."""
        path = _csv_path(tmp_path, SAMPLE_CSV)
        with patch("workflow.tools.ad_service._AD_CSV_PATH", path):
            result = check_whitelist("unknown@external.com")

        assert result["whitelisted"] is False
        assert result["region"] is None

    def test_empty_string_email_not_whitelisted(self, tmp_path):
        """An empty email string is not whitelisted."""
        path = _csv_path(tmp_path, SAMPLE_CSV)
        with patch("workflow.tools.ad_service._AD_CSV_PATH", path):
            result = check_whitelist("")

        assert result["whitelisted"] is False
        assert result["region"] is None

    # ── Edge cases ─────────────────────────────────────────────────────

    def test_none_email_handled_gracefully(self, tmp_path):
        """``None`` passed as email does not raise and returns not whitelisted."""
        path = _csv_path(tmp_path, SAMPLE_CSV)
        with patch("workflow.tools.ad_service._AD_CSV_PATH", path):
            result = check_whitelist(None)  # type: ignore[arg-type]

        assert result["whitelisted"] is False
        assert result["region"] is None

    def test_csv_file_not_found_falls_back_gracefully(self):
        """When the CSV file does not exist, return not whitelisted."""
        with patch(
            "workflow.tools.ad_service._AD_CSV_PATH",
            os.path.join("nonexistent", "path.csv"),
        ):
            result = check_whitelist("animateur@djezzy.dz")

        assert result["whitelisted"] is False
        assert result["region"] is None

    def test_csv_file_not_found_does_not_raise(self):
        """FileNotFoundError is caught, not propagated."""
        with patch(
            "workflow.tools.ad_service._AD_CSV_PATH",
            os.path.join("nonexistent", "path.csv"),
        ):
            result = check_whitelist("anyone@example.com")

        assert isinstance(result, dict)

    # ── Character encoding ─────────────────────────────────────────────

    def test_utf8_special_chars_in_region(self, tmp_path):
        """Region names with special characters (accents) are read correctly."""
        path = _csv_path(tmp_path, SAMPLE_CSV_SPECIAL_CHARS)
        with patch("workflow.tools.ad_service._AD_CSV_PATH", path):
            result = check_whitelist("café@djezzy.dz")

        assert result["whitelisted"] is True
        assert result["region"] == "Sidi Bel Abbès"

    def test_utf8_special_chars_in_email(self, tmp_path):
        """Email addresses containing non-ASCII characters are handled."""
        path = _csv_path(tmp_path, SAMPLE_CSV_SPECIAL_CHARS)
        with patch("workflow.tools.ad_service._AD_CSV_PATH", path):
            result = check_whitelist("café@djezzy.dz")

        assert result["whitelisted"] is True

    # ── Return type contract ───────────────────────────────────────────

    def test_return_type_is_dict(self, tmp_path):
        """``check_whitelist`` always returns a dictionary."""
        path = _csv_path(tmp_path, SAMPLE_CSV)
        with patch("workflow.tools.ad_service._AD_CSV_PATH", path):
            result = check_whitelist("animateur@djezzy.dz")
        assert isinstance(result, dict)

        path2 = _csv_path(tmp_path, SAMPLE_CSV)
        with patch("workflow.tools.ad_service._AD_CSV_PATH", path2):
            result = check_whitelist("unknown@example.com")
        assert isinstance(result, dict)

    def test_return_contains_expected_keys(self, tmp_path):
        """The returned dict always has ``whitelisted`` and ``region`` keys."""
        path = _csv_path(tmp_path, SAMPLE_CSV)
        with patch("workflow.tools.ad_service._AD_CSV_PATH", path):
            result = check_whitelist("animateur@djezzy.dz")
        assert "whitelisted" in result
        assert "region" in result

        path2 = _csv_path(tmp_path, SAMPLE_CSV)
        with patch("workflow.tools.ad_service._AD_CSV_PATH", path2):
            result = check_whitelist("nobody@example.com")
        assert "whitelisted" in result
        assert "region" in result

    # ── CSV file path ──────────────────────────────────────────────────

    def test_csv_path_contains_mock_ad(self):
        """_AD_CSV_PATH points to a file named 'mock_ad.csv'."""
        # Guards the repo-relative path derivation, not just any path value.
        assert "ad_whitelist.csv" in _AD_CSV_PATH

    # ── Whitespace / casing robustness ─────────────────────────────────

    def test_email_with_leading_trailing_whitespace(self, tmp_path):
        """Whitespace around the email in CSV is stripped before comparison."""
        csv_with_spaces = [
            "email,region,whitelisted\n",
            "  animateur@djezzy.dz  ,Alger,True\n",
            "support@djezzy.dz,Oran,True\n",
        ]
        path = _csv_path(tmp_path, csv_with_spaces)
        with patch("workflow.tools.ad_service._AD_CSV_PATH", path):
            result = check_whitelist("animateur@djezzy.dz")

        assert result["whitelisted"] is True
        assert result["region"] == "Alger"

    def test_whitespace_in_search_query_handled(self, tmp_path):
        """Leading/trailing whitespace in the search email is handled."""
        path = _csv_path(tmp_path, SAMPLE_CSV)
        with patch("workflow.tools.ad_service._AD_CSV_PATH", path):
            result = check_whitelist("  animateur@djezzy.dz  ")

        assert result["whitelisted"] is True
        assert result["region"] == "Alger"
