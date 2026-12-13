#!/usr/bin/env python3
"""
SNOC Ingestion — Entry point.

Parses command-line arguments and starts either the IMAP listener, the
REST API, or both (listener in a background thread).
"""

import argparse
import logging
import pathlib
import threading

from ingestion.api import app, run_api
from ingestion.listener import run_listener

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

# Ensure logs/ directory exists
_log_dir = pathlib.Path(__file__).resolve().parent.parent / "logs"
_log_dir.mkdir(parents=True, exist_ok=True)

# Dual output: console + logs/ingestion.log (file created above), ISO-8601 timestamps.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(str(_log_dir / "ingestion.log"), encoding="utf-8"),
    ],
)

# Silence noisy third-party loggers
logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
logging.getLogger("psycopg2").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def main() -> None:
    """Parse arguments and launch the requested mode(s)."""
    parser = argparse.ArgumentParser(
        description="SNOC Email Ingestion — poll Gmail and/or serve API.",
    )
    parser.add_argument(
        "--mode",
        choices=["listen", "api", "both"],
        default="listen",
        help=(
            "Operation mode. "
            "'listen' (default) polls Gmail IMAP; "
            "'api' serves the REST fallback; "
            "'both' runs listener in background + API in foreground."
        ),
    )
    args = parser.parse_args()

    mode = args.mode
    logger.info("Starting SNOC Ingestion in '%s' mode.", mode)

    if mode == "listen":
        run_listener()
    elif mode == "api":
        run_api()
    elif mode == "both":
        # Listener runs in a daemon thread so it exits when the main thread dies.
        t = threading.Thread(target=run_listener, daemon=True)
        t.start()
        # The API blocks the main thread; the listener polls in the background.
        run_api()


if __name__ == "__main__":
    main()
