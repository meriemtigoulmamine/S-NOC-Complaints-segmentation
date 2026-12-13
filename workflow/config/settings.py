"""
SNOC Workflow — Configuration.

Loads environment variables from the project root ``.env`` file and exposes
them as module-level constants.  Call ``validate()`` at startup to confirm
that all required variables are present.
"""

from __future__ import annotations

import os
from typing import Optional

from dotenv import load_dotenv

# ── Load .env from the project root ───────────────────────────────────────
# workflow/config/settings.py → workflow/ → project root
_env_path = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
load_dotenv(dotenv_path=_env_path)


# ---------------------------------------------------------------------------
# Required settings
# ---------------------------------------------------------------------------

DATABASE_URL: Optional[str] = os.getenv("DATABASE_URL")
"""PostgreSQL connection string.  Required."""

GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")
"""Google Gemini API key used for LLM-based extraction.  Required when USE_LOCAL_LLM is false."""

# Parse the env string to bool: only "1", "true", "yes" (case-insensitive) count.
USE_LOCAL_LLM: bool = os.getenv("USE_LOCAL_LLM", "").lower() in ("1", "true", "yes")
"""If true, use local vLLM/Ollama endpoint instead of Gemini API."""

LOCAL_LLM_URL: str = os.getenv("LOCAL_LLM_URL", "http://localhost:8003/v1")
"""Base URL for the local LLM (vLLM or Ollama) with OpenAI-compatible API."""

LOCAL_LLM_API_KEY: str = os.getenv("LOCAL_LLM_API_KEY", "me-e445d8c2eb68551c1c37a587")
"""API key for the local vLLM server."""

LOCAL_LLM_MODEL: str = os.getenv("LOCAL_LLM_MODEL", "google/gemma-4-12B-it")
"""Model name to use with the local LLM endpoint."""

# ---------------------------------------------------------------------------
# Optional settings with defaults
# ---------------------------------------------------------------------------

POLL_INTERVAL: int = int(os.getenv("POLL_INTERVAL", "120"))
"""Seconds to wait between polling iterations in the main loop."""

VERSION: str = os.getenv("VERSION", "nacer")
"""Team identifier used to scope pending-email queries (e.g. 'nacer', 'amira')."""

LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
"""Logging level: DEBUG, INFO, WARNING, ERROR, or CRITICAL."""

# ---------------------------------------------------------------------------
# SMTP (Gmail Service)
# ---------------------------------------------------------------------------

SMTP_HOST: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
"""SMTP server hostname (default smtp.gmail.com)."""

SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
"""SMTP server port (default 587 for STARTTLS)."""

SMTP_USERNAME: Optional[str] = os.getenv("SMTP_USERNAME", os.getenv("GMAIL_EMAIL"))
"""SMTP username (typically the email address). Falls back to GMAIL_EMAIL."""

SMTP_PASSWORD: Optional[str] = os.getenv("SMTP_PASSWORD", os.getenv("GMAIL_APP_PASSWORD"))
"""SMTP password or app-specific password. Falls back to GMAIL_APP_PASSWORD."""

MAIL_FROM: str = os.getenv("MAIL_FROM", os.getenv("SMTP_USERNAME", os.getenv("GMAIL_EMAIL", "noreply@snoc.dz")))
"""From-address for outgoing emails. Defaults to SMTP_USERNAME or GMAIL_EMAIL if set."""

# ---------------------------------------------------------------------------
# SNOC Service
# ---------------------------------------------------------------------------

SNOC_BASE_URL: str = os.getenv("SNOC_BASE_URL", "http://localhost:13099")
"""Base URL for the SNOC REST API."""

SNOC_API_KEY: Optional[str] = os.getenv("SNOC_API_KEY")
"""API key for authenticating with the SNOC service."""

# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def validate() -> None:
    """Raise ``RuntimeError`` if any required environment variable is missing.

    Call this once at application startup to fail fast when configuration
    is incomplete.
    """
    missing: list[str] = []
    if not DATABASE_URL:
        missing.append("DATABASE_URL")
    # GEMINI_API_KEY is only required when the local LLM is not used.
    if not USE_LOCAL_LLM and not GEMINI_API_KEY:
        missing.append("GEMINI_API_KEY")
    if missing:
        raise RuntimeError(
            "Missing required environment variable(s): "
            f"{', '.join(missing)}. "
            "Ensure they are set in the .env file at the project root "
            "or exported in the shell environment."
        )
