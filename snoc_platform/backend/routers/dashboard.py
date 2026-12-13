"""
Dashboard endpoints: KPIs, workflow health/timeline, email trends,
operations breakdowns, recent activity, insights, notifications,
system status, and an aggregated /full payload.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from schemas import (
    KpiResponse, OperationTypeCount, WorkflowHealthItem, WorkflowStage,
    EmailTrendItem, HourlyTrendItem, InsightItem, OperationLogResponse, DashboardResponse,
    NotificationResponse, NotificationCreate, MarkNotificationsReadRequest,
    SystemStatusResponse,
)
from services.snoc_service import (
    get_kpis, get_recent_operations, get_operations_by_type,
)

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

# Color mapping per workflow status, consumed by the frontend charts
_WORKFLOW_COLORS = {
    "received": "#2563EB",
    "completed": "#4ADE80",
    "processing": "#B38F6F",
    "waiting": "#C18D39",
    "failed": "#D0004B",
    "escalated": "#C60000",
    "in_review": "#F59E0B",
    "resolved": "#16A34A",
    "success": "#4ADE80",
}


@router.get("/kpis", response_model=KpiResponse)
def kpis(db: Session = Depends(get_db)):
    return get_kpis(db)


@router.get("/workflow-health", response_model=list[WorkflowHealthItem])
def workflow_health(db: Session = Depends(get_db)):
    from models import SNOCOperation
    from sqlalchemy import func

    total = db.query(SNOCOperation).count()
    if total == 0:
        # Hardcoded demo data when there are no operations yet
        return [
            WorkflowHealthItem(name="Completed", value=65, color=_WORKFLOW_COLORS["completed"]),
            WorkflowHealthItem(name="Processing", value=20, color=_WORKFLOW_COLORS["processing"]),
            WorkflowHealthItem(name="Waiting", value=15, color=_WORKFLOW_COLORS["waiting"]),
        ]

    # Group operations by status and convert counts to percentages
    rows = (
        db.query(SNOCOperation.status, func.count(SNOCOperation.id))
        .group_by(SNOCOperation.status)
        .all()
    )
    result = []
    for status, count in rows:
        pct = round(count / total * 100, 1)
        # success/completed both display as "Completed"
        label = "Completed" if status in ("success", "completed") else " ".join(w.capitalize() for w in status.split("_"))
        color = _WORKFLOW_COLORS.get(status, "#AD9E89")
        result.append(WorkflowHealthItem(name=label, value=pct, color=color))
    return result


@router.get("/workflow-timeline", response_model=list[WorkflowStage])
def workflow_timeline(db: Session = Depends(get_db)):
    from models import SNOCOperation
    from sqlalchemy import func

    total = db.query(SNOCOperation).count()
    if total == 0:
        # Hardcoded demo timeline when there are no operations yet
        return [
            WorkflowStage(name="Receive Email", percentage=95),
            WorkflowStage(name="Whitelist", percentage=20),
            WorkflowStage(name="Extraction", percentage=99),
            WorkflowStage(name="Validation", percentage=60),
            WorkflowStage(name="Business API", percentage=90),
            WorkflowStage(name="Completed", percentage=98),
        ]

    rows = (
        db.query(SNOCOperation.status, func.count(SNOCOperation.id))
        .group_by(SNOCOperation.status)
        .all()
    )
    status_map = {s: c for s, c in rows}
    # Only the final "Completed" stage is derived from real data; the rest are
    # fixed demo percentages
    stages = [
        WorkflowStage(name="Receive Email", percentage=95),
        WorkflowStage(name="Whitelist", percentage=20),
        WorkflowStage(name="Extraction", percentage=99),
        WorkflowStage(name="Validation", percentage=60),
        WorkflowStage(name="Business API", percentage=90),
        WorkflowStage(name="Completed", percentage=round(status_map.get("success", 0) / total * 100, 1) if total > 0 else 0),
    ]
    return stages


@router.get("/email-trend", response_model=list[EmailTrendItem])
def email_trend(db: Session = Depends(get_db)):
    from models import SNOCEmail
    from sqlalchemy import func, cast, Date

    # Daily email counts from the emails table
    rows = (
        db.query(cast(SNOCEmail.timestamp, Date).label("day"), func.count(SNOCEmail.email_id))
        .group_by(cast(SNOCEmail.timestamp, Date))
        .order_by(cast(SNOCEmail.timestamp, Date))
        .all()
    )
    if not rows:
        # Hardcoded demo trend when the emails table is empty
        return [
            EmailTrendItem(date="2026-07-20", count=5),
            EmailTrendItem(date="2026-07-21", count=8),
            EmailTrendItem(date="2026-07-22", count=12),
            EmailTrendItem(date="2026-07-23", count=7),
            EmailTrendItem(date="2026-07-24", count=15),
            EmailTrendItem(date="2026-07-25", count=10),
            EmailTrendItem(date="2026-07-26", count=6),
        ]
    return [EmailTrendItem(date=str(day), count=count) for day, count in rows]


@router.get("/email-trend-hourly", response_model=list[HourlyTrendItem])
def email_trend_hourly(db: Session = Depends(get_db)):
    from models import SNOCEmail
    from sqlalchemy import func

    # Hour-of-day email distribution
    rows = (
        db.query(func.extract("hour", SNOCEmail.timestamp).label("hour"), func.count(SNOCEmail.email_id))
        .group_by(func.extract("hour", SNOCEmail.timestamp))
        .order_by(func.extract("hour", SNOCEmail.timestamp))
        .all()
    )
    if not rows:
        # Hardcoded demo distribution when the emails table is empty
        return [
            HourlyTrendItem(hour=8, count=4),
            HourlyTrendItem(hour=9, count=6),
            HourlyTrendItem(hour=10, count=8),
            HourlyTrendItem(hour=11, count=5),
            HourlyTrendItem(hour=12, count=3),
            HourlyTrendItem(hour=13, count=7),
            HourlyTrendItem(hour=14, count=6),
            HourlyTrendItem(hour=15, count=4),
            HourlyTrendItem(hour=16, count=2),
        ]
    return [HourlyTrendItem(hour=int(hour), count=count) for hour, count in rows]


@router.get("/operations-by-type", response_model=list[OperationTypeCount])
def operations_by_type(db: Session = Depends(get_db)):
    return get_operations_by_type(db)


@router.get("/operations-by-region", response_model=list[OperationTypeCount])
def operations_by_region(db: Session = Depends(get_db)):
    from models import SNOCEmail
    from sqlalchemy import func

    # Emails grouped by the sender region from the whitelist metadata
    rows = (
        db.query(SNOCEmail.region, func.count(SNOCEmail.email_id))
        .filter(SNOCEmail.region.isnot(None))
        .group_by(SNOCEmail.region)
        .order_by(func.count(SNOCEmail.email_id).desc())
        .all()
    )
    if not rows:
        # Hardcoded demo regions when no emails carry a region
        return [
            OperationTypeCount(name="Tunis", count=12),
            OperationTypeCount(name="Alger", count=8),
            OperationTypeCount(name="Oran", count=5),
            OperationTypeCount(name="Constantine", count=3),
        ]
    return [OperationTypeCount(name=str(region), count=count) for region, count in rows]


@router.get("/recent-activity", response_model=list[OperationLogResponse])
def recent_activity(db: Session = Depends(get_db)):
    # Last 10 operations as an activity feed
    return get_recent_operations(db, limit=10)


@router.get("/insights", response_model=list[InsightItem])
def insights(db: Session = Depends(get_db)):
    from models import SNOCAccount, SNOCOperation
    from sqlalchemy import func

    # Most complained-about POS
    top_pos = (
        db.query(SNOCAccount.pos_code, func.count(SNOCOperation.id).label("cnt"))
        .join(SNOCOperation, SNOCAccount.id == SNOCOperation.account_id)
        .group_by(SNOCAccount.pos_code)
        .order_by(func.count(SNOCOperation.id).desc())
        .first()
    )
    # Region with the most accounts
    top_region = (
        db.query(SNOCAccount.region, func.count(SNOCAccount.id).label("cnt"))
        .group_by(SNOCAccount.region)
        .order_by(func.count(SNOCAccount.id).desc())
        .first()
    )
    # Most frequent operation type
    top_op = (
        db.query(SNOCOperation.operation_type, func.count(SNOCOperation.id).label("cnt"))
        .group_by(SNOCOperation.operation_type)
        .order_by(func.count(SNOCOperation.id).desc())
        .first()
    )

    return [
        InsightItem(label="Most problematic POS", value=top_pos[0] if top_pos else "N/A"),
        InsightItem(label="Most active region", value=top_region[0] if top_region else "N/A"),
        InsightItem(label="Most requested operation today", value=top_op[0] if top_op else "N/A"),
    ]


@router.get("/notifications", response_model=list[NotificationResponse])
def notifications(db: Session = Depends(get_db)):
    from models import SNOCOperation
    from datetime import datetime, timezone, timedelta

    # Get pending escalations
    escalations = db.query(SNOCOperation).filter(
        SNOCOperation.operation_type == "escalation",
        SNOCOperation.status == "escalated"
    ).order_by(SNOCOperation.created_at.desc()).limit(10).all()

    # Get failed operations in last 24h
    day_ago = datetime.now(timezone.utc) - timedelta(days=1)
    failed_ops = db.query(SNOCOperation).filter(
        SNOCOperation.status == "failed",
        SNOCOperation.created_at >= day_ago
    ).order_by(SNOCOperation.created_at.desc()).limit(10).all()

    # Get successful operations in last hour (for info)
    hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
    recent_success = db.query(SNOCOperation).filter(
        SNOCOperation.status == "success",
        SNOCOperation.created_at >= hour_ago
    ).order_by(SNOCOperation.created_at.desc()).limit(5).all()

    notifications = []

    # Escalations - high severity
    for esc in escalations:
        details = esc.details or {}
        notifications.append(NotificationResponse(
            id=f"esc-{esc.id}",
            title="Escalation Pending",
            message=f"POS {details.get('pos_code', 'Unknown')}: {details.get('reason', 'Requires review')}",
            time=esc.created_at.isoformat() if esc.created_at else datetime.now(timezone.utc).isoformat(),
            read=False,
            type="escalation",
            severity="high",
        ))

    # Failed operations - high severity
    for op in failed_ops:
        notifications.append(NotificationResponse(
            id=f"fail-{op.id}",
            title="Operation Failed",
            message=f"{op.operation_type.replace('_', ' ').title()} failed for POS {op.account_id}",
            time=op.created_at.isoformat() if op.created_at else datetime.now(timezone.utc).isoformat(),
            read=False,
            type="failure",
            severity="high",
        ))

    # Recent successes - low severity (info)
    for op in recent_success:
        notifications.append(NotificationResponse(
            id=f"success-{op.id}",
            title="Operation Completed",
            message=f"{op.operation_type.replace('_', ' ').title()} completed successfully",
            time=op.created_at.isoformat() if op.created_at else datetime.now(timezone.utc).isoformat(),
            read=True,
            type="success",
            severity="low",
        ))

    # Sort by time desc
    notifications.sort(key=lambda n: n.time, reverse=True)
    return notifications[:20]


@router.post("/notifications/mark-read")
def mark_notifications_read(
    request: MarkNotificationsReadRequest,
    db: Session = Depends(get_db)
):
    """Mark notifications as read. If no IDs provided, mark all unread as read."""
    # Notifications are computed on the fly (no persistence), so marking read is a no-op
    return {"success": True, "marked_count": 0}


@router.post("/notifications", response_model=NotificationResponse)
def create_notification(
    notification: NotificationCreate,
    db: Session = Depends(get_db)
):
    """Create a new notification (e.g., when an operation is executed)."""
    from datetime import datetime, timezone
    import uuid
    
    # Returns an in-memory notification; not persisted anywhere
    notif = NotificationResponse(
        id=notification.operation_id or f"notif-{uuid.uuid4().hex[:8]}",
        title=notification.title,
        message=notification.message,
        time=datetime.now(timezone.utc).isoformat(),
        read=False,
        type=notification.type,
        severity=notification.severity,
    )
    return notif


@router.get("/system-status", response_model=SystemStatusResponse)
def system_status(db: Session = Depends(get_db)):
    from datetime import datetime, timezone, timedelta
    from models import SNOCOperation
    from sqlalchemy import func
    import time, os, httpx

    ts = datetime.now(timezone.utc).isoformat()

    # ── Database check ──
    db_latency = None
    db_status = "disconnected"
    try:
        # Measure a trivial query's round-trip time as latency
        t0 = time.perf_counter()
        db.execute(func.now())
        db_latency = round((time.perf_counter() - t0) * 1000, 1)
        db_status = "connected"
    except Exception:
        db_status = "disconnected"

    # ── Agent check ──
    agent_active = False
    ingestion_active = False
    try:
        # Probe the workflow agent container's health endpoint
        agent_url = os.getenv("AGENT_URL", "http://snoc-agent:8000")
        r = httpx.get(f"{agent_url}/health", timeout=5)
        if r.status_code == 200:
            agent_active = True
            body = r.json()
            ingestion_active = body.get("database") == "connected"
    except Exception:
        agent_active = False

    # ── Last hour ops ──
    ops_last_hour = None
    last_op = None
    try:
        since = datetime.now(timezone.utc) - timedelta(hours=1)
        ops_last_hour = db.query(func.count(SNOCOperation.id)).filter(
            SNOCOperation.created_at >= since
        ).scalar() or 0

        last_op_row = db.query(SNOCOperation.created_at).order_by(
            SNOCOperation.created_at.desc()
        ).first()
        if last_op_row:
            last_op = last_op_row[0].isoformat()
    except Exception:
        pass

    backend_status = "healthy" if db_status == "connected" else "degraded"

    return SystemStatusResponse(
        backend=backend_status,
        database=db_status,
        agent_active=agent_active,
        ingestion_active=ingestion_active,
        last_operation=last_op,
        timestamp=ts,
        database_latency_ms=db_latency,
        operations_last_hour=ops_last_hour,
    )


@router.get("/full", response_model=DashboardResponse)
def full_dashboard(db: Session = Depends(get_db)):
    # Aggregate every dashboard widget into a single response
    kpi_data = get_kpis(db)
    health_data = workflow_health(db)
    timeline_data = workflow_timeline(db)
    trend_data = email_trend(db)
    ops_data = operations_by_type(db)
    activity_data = recent_activity(db)
    insight_data = insights(db)

    return DashboardResponse(
        kpis=KpiResponse(**kpi_data),
        workflow_health=health_data,
        workflow_timeline=timeline_data,
        email_trend=trend_data,
        operations_by_type=ops_data,
        recent_activity=activity_data,
        insights=insight_data,
    )
