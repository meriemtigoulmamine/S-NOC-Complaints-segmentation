"""
SNOC Ingestion — REST API.

FastAPI application that provides a fallback mechanism to manually inject
test emails, a health-check endpoint, and log streaming.
"""

import asyncio
import logging
import os
import pathlib
import uuid
from datetime import datetime, timezone
from typing import Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from ingestion.config import API_HOST, API_PORT
from ingestion.db import EmailDB

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Log file paths
# ---------------------------------------------------------------------------

_PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
_WORKFLOW_LOG = _PROJECT_ROOT / "logs" / "workflow.log"
_INGESTION_LOG = _PROJECT_ROOT / "logs" / "ingestion.log"
_LOG_FILES = {
    "workflow": _WORKFLOW_LOG,
    "ingestion": _INGESTION_LOG,
}

# ---------------------------------------------------------------------------
# FastAPI application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="SNOC Ingestion API",
    description="Fallback REST API for manually injecting / testing emails, plus log streaming.",
    version="0.1.0",
)

# Permissive CORS: any origin may call the API with credentials.
# Development convenience — browsers normally reject "*" + credentials.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------

class EmailIngest(BaseModel):
    """Payload for the ``POST /ingest`` endpoint."""

    subject: str
    body: str
    requester_email: str
    timestamp: Optional[str] = None


class IngestResponse(BaseModel):
    """Response returned after a successful ingestion."""

    email_id: str
    detail: str


class HealthResponse(BaseModel):
    """Response for the health check endpoint."""

    status: str
    database: str


# ---------------------------------------------------------------------------
# EmailDB singleton (lazy-initialised on first request)
# ---------------------------------------------------------------------------

_db: Optional[EmailDB] = None


def _get_db() -> EmailDB:
    """Return the shared :class:`EmailDB` instance, creating it if needed."""
    global _db
    if _db is None:
        from ingestion.config import (
            DATABASE_URL,
            DB_HOST,
            DB_NAME,
            DB_PASSWORD,
            DB_PORT,
            DB_USER,
        )

        if DATABASE_URL:
            _db = EmailDB(database_url=DATABASE_URL)
        else:
            _db = EmailDB(
                host=DB_HOST,
                port=DB_PORT,
                dbname=DB_NAME,
                user=DB_USER,
                password=DB_PASSWORD,
            )
    return _db


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.post("/ingest", response_model=IngestResponse)
def ingest_email(email: EmailIngest):
    """Manually inject an email for testing.

    Creates a single row in PostgreSQL and returns the generated ``email_id``.
    The LangGraph workflow will pick it up on the next poll cycle.
    """
    # New random UUID per POST — the API path does not deduplicate emails.
    email_id = str(uuid.uuid4())

    # Use the client-supplied timestamp, or fall back to current UTC time.
    if email.timestamp:
        timestamp = email.timestamp
    else:
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")

    email_data = {
        "email_id": email_id,
        "requester_email": email.requester_email,
        "subject": email.subject,
        "body": email.body,
        # For the API the raw_email is a JSON string containing a brief record
        # of the API call (not a full RFC822 message as in the IMAP case).
        "raw_email": email.model_dump_json(),
        "timestamp": timestamp,
    }

    try:
        db = _get_db()
        db.insert_email(email_data)
    except Exception as exc:
        logger.exception("Failed to ingest email via API.")
        raise HTTPException(status_code=500, detail=str(exc))

    logger.info("API ingested email_id=%s from=%s", email_id, email.requester_email)
    return IngestResponse(email_id=email_id, detail="Email ingested successfully.")


@app.get("/health", response_model=HealthResponse)
def health():
    """Health check — verify the database connection is alive."""
    try:
        db = _get_db()
        db_ok = db.health()
    except Exception:
        db_ok = False

    if db_ok:
        return HealthResponse(status="ok", database="connected")
    else:
        return HealthResponse(status="degraded", database="disconnected")


# ---------------------------------------------------------------------------
# Log endpoints
# ---------------------------------------------------------------------------


def _read_last_lines(path: pathlib.Path, n: int) -> str:
    """Return the last *n* lines of a file, efficiently."""
    if not path.exists():
        return ""
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        # Read from end for large files
        try:
            f.seek(0, os.SEEK_END)
            pos = f.tell()
            lines: list[str] = []
            blocksize = 2048
            while pos > 0 and len(lines) < n:
                read_size = min(blocksize, pos)
                pos -= read_size
                f.seek(pos)
                chunk = f.read(read_size)
                lines = chunk.splitlines() + lines
            return "\n".join(lines[-n:])
        except Exception:
            # Seek-based tail failed (e.g. unusual file layout) — read the whole file.
            f.seek(0)
            return f.read()


@app.get("/logs/{log_name}")
def get_logs(
    log_name: str,
    lines: int = Query(50, ge=1, le=500),
):
    """Return the last *lines* lines of the named log file.

    Supported log names: ``workflow``, ``ingestion``, or ``all``.
    """
    if log_name == "all":
        result = {}
        for name, path in _LOG_FILES.items():
            result[name] = _read_last_lines(path, lines)
        return result

    path = _LOG_FILES.get(log_name)
    if path is None:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown log '{log_name}'. Try 'workflow', 'ingestion', or 'all'.",
        )
    return {"log": log_name, "content": _read_last_lines(path, lines)}


@app.get("/logs/{log_name}/stream")
async def stream_logs(
    log_name: str,
    request: Request,
    tail: int = Query(20, ge=0, le=200),
):
    """SSE endpoint that tails the named log file(s) in real time.

    Sends the last *tail* lines immediately, then streams new lines as
    they are written. Supports ``workflow``, ``ingestion``, or ``all``
    (merges both).
    """
    if log_name == "all":
        return await _stream_merged(request, tail)

    path = _LOG_FILES.get(log_name)
    if path is None:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown log '{log_name}'. Try 'workflow', 'ingestion', or 'all'.",
        )

    async def event_stream():
        # Wait for file to exist (it might not be created yet)
        while not path.exists():
            yield "data: [system] Log file not yet created — waiting...\n\n"
            await asyncio.sleep(2)
            if await request.is_disconnected():
                return

        # Send initial tail
        if tail > 0:
            initial = _read_last_lines(path, tail)
            if initial:
                for line in initial.split('\n'):
                    yield f"data: {line}\n\n"

        # Tail new lines
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                f.seek(0, os.SEEK_END)
                while True:
                    if await request.is_disconnected():
                        break
                    line = f.readline()
                    if line:
                        yield f"data: {line.rstrip()}\n\n"
                    else:
                        await asyncio.sleep(0.5)
        except Exception as exc:
            yield f"data: [system] Stream error: {exc}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def _stream_merged(request: Request, tail: int):
    """SSE that merges lines from both workflow and ingestion logs."""
    # Only tail logs that currently exist; missing files are skipped.
    paths = [p for p in _LOG_FILES.values() if p.exists()]

    async def merged_stream():
        # Send initial tail from each
        if tail > 0:
            for p in paths:
                content = _read_last_lines(p, tail)
                if content:
                    yield f"data: [{p.stem}] {content}\n\n"

        # Tail all files concurrently
        handles = []
        try:
            for p in paths:
                f = open(p, "r", encoding="utf-8", errors="replace")
                f.seek(0, os.SEEK_END)
                handles.append(f)

            while True:
                if await request.is_disconnected():
                    break
                for f in handles:
                    line = f.readline()
                    if line:
                        source = pathlib.Path(f.name).stem
                        yield f"data: [{source}] {line.rstrip()}\n\n"
                await asyncio.sleep(0.3)
        except Exception as exc:
            yield f"event: error\ndata: {exc}\n\n"
        finally:
            for f in handles:
                f.close()

    return StreamingResponse(
        merged_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# Standalone entry (can also be started via uvicorn from main.py)
# ---------------------------------------------------------------------------

def run_api() -> None:
    """Start the FastAPI application with uvicorn."""
    logger.info("Starting API on %s:%d ...", API_HOST, API_PORT)
    uvicorn.run(
        "ingestion.api:app",
        host=API_HOST,
        port=API_PORT,
        log_level="info",
    )
