"""
SNOC Ingestion — Configuration.

Load all configuration from environment variables with sensible defaults
for local development.  Raises a clear error if the mandatory
``GMAIL_APP_PASSWORD`` is not set.
"""

import os

from dotenv import load_dotenv

# Load .env from the project root (parent of ingestion/)
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), os.pardir, ".env"))


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _fail(msg: str) -> None:
    # Abort startup with a clear message when a required setting is missing.
    raise RuntimeError(msg)


# ---------------------------------------------------------------------------
# Gmail IMAP
# ---------------------------------------------------------------------------

GMAIL_EMAIL: str = os.getenv("GMAIL_EMAIL", "snoc.inbox@gmail.com")

# Mandatory credential: fail fast at import time instead of at IMAP connect time.
GMAIL_APP_PASSWORD: str | None = os.getenv("GMAIL_APP_PASSWORD")
if not GMAIL_APP_PASSWORD:
    _fail(
        "GMAIL_APP_PASSWORD environment variable is required. "
        "Set it in your .env file or export it before running the ingestion."
    )

IMAP_SERVER: str = os.getenv("IMAP_SERVER", "imap.gmail.com")
IMAP_PORT: int = int(os.getenv("IMAP_PORT", "993"))
POLL_INTERVAL: int = int(os.getenv("POLL_INTERVAL", "30"))  # seconds

# ---------------------------------------------------------------------------
# PostgreSQL
# ---------------------------------------------------------------------------

# DATABASE_URL takes priority over individual host/port/name/user/password
DATABASE_URL: str | None = os.getenv("DATABASE_URL")

DB_HOST: str = os.getenv("DB_HOST", "localhost")
DB_PORT: int = int(os.getenv("DB_PORT", "5432"))
DB_NAME: str = os.getenv("DB_NAME", "snoc")
DB_USER: str = os.getenv("DB_USER", "snoc")
DB_PASSWORD: str = os.getenv("DB_PASSWORD", "snoc")

# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------

# Bind to all interfaces so the API is reachable from containers/network.
API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
# Railway injects PORT env var; fall back to API_PORT, then 8000
API_PORT: int = int(os.getenv("API_PORT", os.getenv("PORT", "8000")))
