"""
Central configuration for the SNOC backend.

Loads environment variables from the repository root .env file and exposes
database, API, JWT, Gemini, and CORS settings with local-development defaults.
"""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

# Load the repository-root .env (two levels up from this file: snoc_platform/backend/config.py)
_backend_dir = Path(__file__).resolve().parent
load_dotenv(_backend_dir / "../../.env")

DATABASE_URL = os.getenv("DATABASE_URL")
API_HOST = os.getenv("SNOC_API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("SNOC_API_PORT", "8080"))
SNOC_API_KEY = os.getenv("SNOC_API_KEY", "")
# JWT signing secret; falls back to a dev-only value if not configured
JWT_SECRET = os.getenv("JWT_SECRET", "snoc-jwt-secret-change-in-production")
JWT_ALGORITHM = "HS256"
# Token lifetime: 24 hours
JWT_EXPIRY_HOURS = 24

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
# Comma-separated list of allowed frontend origins (split on commas)
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://localhost:13100,http://127.0.0.1:13100,http://localhost:8001").split(",")
