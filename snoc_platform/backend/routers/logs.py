"""
Workflow log endpoints: read the JSONL workflow.log file with filtering,
pagination, sorting, node/workflow-id listing, raw text, and export (JSON/CSV).
"""

from __future__ import annotations

import json
import pathlib
from typing import Optional

from fastapi import APIRouter, Query, Response
from fastapi.responses import JSONResponse, PlainTextResponse

from schemas import WorkflowLogEntry, PaginatedWorkflowLogs

router = APIRouter(prefix="/api/logs", tags=["logs"])

# Directory of this file (snoc_platform/backend/routers)
_SCRIPT_DIR = pathlib.Path(__file__).resolve().parent

def _resolve_log_file() -> pathlib.Path:
    # Search well-known locations depending on how the backend is deployed
    candidates = [
        # Local development: <project_root>/logs/workflow.log
        _SCRIPT_DIR.parent.parent.parent / "logs" / "workflow.log",
        # Docker backend: /logs/workflow.log (when running inside container)
        pathlib.Path("/logs/workflow.log"),
        # Docker agent (shared volume): /app/logs/workflow.log
        pathlib.Path("/app/logs/workflow.log"),
    ]
    for p in candidates:
        if p.exists():
            return p
    # Fall back to local dev path
    return candidates[0]

LOG_FILE = _resolve_log_file()


def _read_logs(
    limit: int = 500,
    offset: int = 0,
    status: Optional[str] = None,
    node: Optional[str] = None,
    search: Optional[str] = None,
    workflow_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    sort_by: Optional[str] = None,
    sort_order: Optional[str] = "desc",
) -> tuple[list[dict], int]:
    # Core reader: parses each JSONL line and applies all filters in memory
    if not LOG_FILE.exists():
        return [], 0
    logs = []
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                # Skip malformed lines rather than failing the whole request
                continue
            if status and entry.get("status") != status:
                continue
            if node and entry.get("node") != node:
                continue
            if workflow_id and entry.get("workflow_id") != workflow_id:
                continue
            if search:
                # Case-insensitive substring search over the most useful fields
                q = search.lower()
                msg = (entry.get("message") or "").lower()
                act = (entry.get("action") or "").lower()
                eid = (entry.get("email_id") or "").lower()
                wid = (entry.get("workflow_id") or "").lower()
                if q not in msg and q not in act and q not in eid and q not in wid:
                    continue
            if start_date:
                # ISO timestamp strings compare lexicographically
                ts = entry.get("timestamp", "")
                if ts < start_date:
                    continue
            if end_date:
                ts = entry.get("timestamp", "")
                if ts > end_date:
                    continue
            logs.append(entry)

    # Sort by a named field, or fall back to file order reversed
    if sort_by in ("timestamp", "duration_ms", "status", "node", "action", "workflow_id"):
        reverse = sort_order != "asc"
        logs.sort(key=lambda e: e.get(sort_by, "") or "", reverse=reverse)
    elif sort_order == "asc":
        logs.reverse()

    total = len(logs)
    # Apply pagination after filtering/sorting (total reflects the filtered set)
    return logs[offset:offset + limit], total


@router.get("/workflow", response_model=PaginatedWorkflowLogs)
def list_logs(
    limit: int = Query(50, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    status: Optional[str] = None,
    node: Optional[str] = None,
    search: Optional[str] = None,
    workflow_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    sort_by: Optional[str] = None,
    sort_order: Optional[str] = Query("desc", pattern="^(asc|desc)$"),
):
    items, total = _read_logs(
        limit=limit,
        offset=offset,
        status=status,
        node=node,
        search=search,
        workflow_id=workflow_id,
        start_date=start_date,
        end_date=end_date,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return PaginatedWorkflowLogs(items=items, total=total)


@router.get("/workflow/nodes")
def list_nodes():
    # Distinct node names seen in the log file
    if not LOG_FILE.exists():
        return []
    nodes = set()
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
                if node := entry.get("node"):
                    nodes.add(node)
            except json.JSONDecodeError:
                continue
    return sorted(nodes)


@router.get("/workflow/ids")
def list_workflow_ids(
    limit: int = Query(100, ge=1, le=1000),
    status: Optional[str] = None,
    search: Optional[str] = None,
):
    """Return distinct workflow IDs with their latest entry info (timestamp, email_id, status)."""
    if not LOG_FILE.exists():
        return []
    # For each workflow ID keep the entry with the latest timestamp
    seen: dict[str, dict] = {}
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            wid = entry.get("workflow_id")
            if not wid:
                continue
            if status and entry.get("status") != status:
                continue
            if search:
                q = search.lower()
                msg = (entry.get("message") or "").lower()
                eid = (entry.get("email_id") or "").lower()
                if q not in msg and q not in wid.lower() and q not in eid:
                    continue
            ts = entry.get("timestamp", "")
            if wid not in seen or ts > seen[wid].get("timestamp", ""):
                seen[wid] = {
                    "workflow_id": wid,
                    "email_id": entry.get("email_id", ""),
                    "timestamp": ts,
                    "status": entry.get("status", ""),
                }
    # Newest first, then capped by limit
    workflows = sorted(seen.values(), key=lambda w: w.get("timestamp", ""), reverse=True)
    return workflows[:limit]


@router.get("/workflow/path/{workflow_id}")
def get_workflow_path(workflow_id: str):
    """Return the ordered execution path (nodes + their outputs) for a workflow."""
    if not LOG_FILE.exists():
        return {"workflow_id": workflow_id, "path": [], "outputs": []}
    entries = []
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("workflow_id") != workflow_id:
                continue
            entries.append(entry)
    # Reconstruct execution order by timestamp
    entries.sort(key=lambda e: e.get("timestamp", ""))
    return {
        "workflow_id": workflow_id,
        "path": ["start"] + [e.get("node", "") for e in entries if e.get("node")] + ["end"],
        "outputs": [
            {
                "node": e.get("node", ""),
                "status": e.get("status", ""),
                "duration_ms": e.get("duration_ms"),
                "action": e.get("action", ""),
                "message": e.get("message", ""),
                "timestamp": e.get("timestamp", ""),
            }
            for e in entries
        ],
    }


@router.get("/workflow/raw")
def raw_logs(
    limit: int = Query(200, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    search: Optional[str] = None,
):
    # Plain-text view of the raw log lines (no JSON parsing)
    if not LOG_FILE.exists():
        return PlainTextResponse("", status_code=200)
    lines = []
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        for line in f:
            raw = line.rstrip("\n\r")
            if not raw:
                continue
            if search:
                q = search.lower()
                if q not in raw.lower():
                    continue
            lines.append(raw)
    total = len(lines)
    chunk = lines[offset:offset + limit]
    body = "\n".join(chunk)
    return PlainTextResponse(
        content=body,
        headers={
            "X-Total-Count": str(total),
            "Content-Type": "text/plain; charset=utf-8",
        },
    )


@router.get("/workflow/export")
def export_logs(
    format: str = Query("json", pattern="^(json|csv)$"),
    status: Optional[str] = None,
    node: Optional[str] = None,
    search: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    logs, _ = _read_logs(limit=5000, status=status, node=node, search=search, start_date=start_date, end_date=end_date)
    if format == "csv":
        # CSV export: flatten the relevant fields into columns
        import csv, io
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["timestamp", "workflow_id", "email_id", "node", "action", "status", "duration_ms", "message"])
        for entry in logs:
            writer.writerow([
                entry.get("timestamp", ""),
                entry.get("workflow_id", ""),
                entry.get("email_id", ""),
                entry.get("node", ""),
                entry.get("action", ""),
                entry.get("status", ""),
                entry.get("duration_ms", ""),
                entry.get("message", ""),
            ])
        return Response(content=output.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=workflow-logs.csv"})
    return JSONResponse(content=logs, headers={"Content-Disposition": "attachment; filename=workflow-logs.json"})


@router.delete("/workflow")
def clear_logs():
    # Wipe the log file (used for demos/cleanup)
    if LOG_FILE.exists():
        LOG_FILE.write_text("")
    return {"status": "ok"}
