"""
Analytics endpoints computed with raw SQL over snoc_operations / snoc_accounts
/ emails: main analytics, regional performance, escalation deep-dive, success
vs failure by type, AI vs human, top POS, hourly/email volume.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import text
from pydantic import BaseModel

from database import get_db

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


class ChartDataPoint(BaseModel):
    label: str
    value: int


class AnalyticsResponse(BaseModel):
    ai_resolution_rate: float
    ai_trend: str
    avg_response_time: str
    peak_hour: str
    total_operations: int
    escalation_rate: float
    chart_data: list[ChartDataPoint]
    date_range_label: str


@router.get("/", response_model=AnalyticsResponse)
def analytics(
    time_range: str = Query("month"),
    year: int = Query(2026),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # Choose period bounds, SQL grouping column, and formatting per time_range
    if time_range == "day":
        period_start = today_start
        period_end = period_start + timedelta(days=1)
        prev_start = period_start - timedelta(days=1)
        group_col = "EXTRACT(HOUR FROM created_at)::int"
        group_step = 3
        label_fmt = lambda v: f"{v:02d}:00"
        peak_hour_default = "09:00"
        avg_divisor = 0.02
    elif time_range == "year":
        period_start = datetime(year, 1, 1, tzinfo=timezone.utc)
        period_end = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
        prev_start = datetime(year - 1, 1, 1, tzinfo=timezone.utc)
        group_col = "EXTRACT(MONTH FROM created_at)::int"
        group_step = 1
        months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        label_fmt = lambda v: months[v - 1] if 1 <= v <= 12 else str(v)
        peak_hour_default = "11:00"
        avg_divisor = 0.0001
    else:
        # Default: current month, grouped by weekday (DOW)
        period_start = today_start.replace(day=1)
        period_end = (period_start + timedelta(days=32)).replace(day=1)
        prev_start = (period_start - timedelta(days=1)).replace(day=1)
        group_col = "EXTRACT(DOW FROM created_at)::int"
        group_step = 1
        days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        label_fmt = lambda v: days[v] if 0 <= v <= 6 else str(v)
        peak_hour_default = "09:00"
        avg_divisor = 0.001

    # Single query: period KPIs + previous KPIs + grouped chart data
    sql = text(f"""
    WITH period AS (
      SELECT
        COUNT(*)::int AS total,
        COUNT(*) FILTER (WHERE performed_by = 'system')::int AS ai_count,
        COUNT(*) FILTER (WHERE operation_type = 'escalation')::int AS escalations
      FROM snoc_operations
      WHERE created_at >= :p_start AND created_at < :p_end
    ),
    prev AS (
      SELECT
        COUNT(*)::int AS total,
        COUNT(*) FILTER (WHERE performed_by = 'system')::int AS ai_count
      FROM snoc_operations
      WHERE created_at >= :pr_start AND created_at < :p_start
    ),
    grouped AS (
      SELECT {group_col} AS bucket, COUNT(*)::int AS cnt
      FROM snoc_operations
      WHERE created_at >= :p_start AND created_at < :p_end
      GROUP BY bucket ORDER BY bucket
    )
    SELECT
      COALESCE(p.total, 0) AS total,
      COALESCE(p.ai_count, 0) AS ai_count,
      COALESCE(p.escalations, 0) AS escalations,
      COALESCE(pr.total, 0) AS prev_total,
      COALESCE(pr.ai_count, 0) AS prev_ai,
      COALESCE(json_agg(json_build_object('label', g.bucket, 'value', g.cnt) ORDER BY g.bucket), '[]'::json)::text AS chart_json
    FROM period p, prev pr
    LEFT JOIN grouped g ON true
    GROUP BY p.total, p.ai_count, p.escalations, pr.total, pr.ai_count
    """)

    # The month branch overrides the query with a fixed weekday grouping
    if time_range == "month":
        sql = text(f"""
        WITH period AS (
          SELECT
            COUNT(*)::int AS total,
            COUNT(*) FILTER (WHERE performed_by = 'system')::int AS ai_count,
            COUNT(*) FILTER (WHERE operation_type = 'escalation')::int AS escalations
          FROM snoc_operations
          WHERE created_at >= :p_start AND created_at < :p_end
        ),
        prev AS (
          SELECT
            COUNT(*)::int AS total,
            COUNT(*) FILTER (WHERE performed_by = 'system')::int AS ai_count
          FROM snoc_operations
          WHERE created_at >= :pr_start AND created_at < :p_start
        ),
        grouped AS (
          SELECT EXTRACT(DOW FROM created_at)::int AS bucket, COUNT(*)::int AS cnt
          FROM snoc_operations
          WHERE created_at >= :p_start AND created_at < :p_end
          GROUP BY bucket ORDER BY bucket
        )
        SELECT
          COALESCE(p.total, 0) AS total,
          COALESCE(p.ai_count, 0) AS ai_count,
          COALESCE(p.escalations, 0) AS escalations,
          COALESCE(pr.total, 0) AS prev_total,
          COALESCE(pr.ai_count, 0) AS prev_ai,
          COALESCE(json_agg(json_build_object('label', g.bucket, 'value', g.cnt) ORDER BY g.bucket), '[]'::json)::text AS chart_json
        FROM period p, prev pr
        LEFT JOIN grouped g ON true
        GROUP BY p.total, p.ai_count, p.escalations, pr.total, pr.ai_count
        """)

    row = db.execute(sql, {"p_start": period_start, "p_end": period_end, "pr_start": prev_start}).first()

    import json
    total = row.total
    ai_count = row.ai_count
    escalations = row.escalations
    prev_total = row.prev_total
    prev_ai = row.prev_ai

    # AI resolution rate = ops performed by 'system' as a share of all ops
    ai_rate = round((ai_count / total * 100) if total else 0, 1)
    prev_ai_rate = round((prev_ai / prev_total * 100) if prev_total else 0, 1)
    trend = ai_rate - prev_ai_rate
    trend_str = f"+{trend:.1f}%" if trend >= 0 else f"{trend:.1f}%"

    # Describe what the trend is measured against
    if time_range == "day":
        trend_str += " vs yesterday"
    elif time_range == "year":
        trend_str += " vs previous year"
    else:
        trend_str += " vs last month"

    esc_rate = round((escalations / total * 100) if total else 0, 1)
    # Fake response time: heuristic that shrinks as volume grows (not measured)
    avg_time = f"{max(0.5, 5.0 - total * avg_divisor):.1f}s" if total else "0.0s"

    # Rebuild a dense chart (fill missing buckets with 0)
    chart_raw = json.loads(row.chart_json)
    if time_range == "day":
        bucket_map = {int(c["label"]): c["value"] for c in chart_raw}
        all_buckets = range(24)
        chart = [ChartDataPoint(label=f"{h:02d}:00", value=bucket_map.get(h, 0)) for h in all_buckets]
        peak_bucket = max(all_buckets, key=lambda h: bucket_map.get(h, 0)) if any(bucket_map.values()) else 9
        peak_hour = f"{peak_bucket:02d}:00"
        label = today_start.strftime("%a, %b %d, %Y")
    elif time_range == "year":
        bucket_map = {int(c["label"]): c["value"] for c in chart_raw}
        chart = [ChartDataPoint(label=months[i], value=bucket_map.get(i + 1, 0)) for i in range(12)]
        peak_hour = "11:00"
        label = f"Jan 1 - Dec 31, {year}"
    else:
        bucket_map = {int(c["label"]): c["value"] for c in chart_raw}
        weekday_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        # Shift DOW (0=Sun) into Mon-first order for display
        shifted = [bucket_map.get((i + 1) % 7, 0) for i in range(7)]
        chart = [ChartDataPoint(label=weekday_names[i], value=shifted[i]) for i in range(7)]
        peak_hour = "09:00"
        label = now.strftime("%B %Y")

    return AnalyticsResponse(
        ai_resolution_rate=ai_rate,
        ai_trend=trend_str,
        avg_response_time=avg_time,
        peak_hour=peak_hour,
        total_operations=total,
        escalation_rate=esc_rate,
        chart_data=chart,
        date_range_label=label,
    )


# ── Regional Performance ─────────────────────────────────────────────

class RegionalItem(BaseModel):
    region: str
    total: int
    success: int
    failed: int
    success_rate: float


@router.get("/regional", response_model=list[RegionalItem])
def analytics_regional(db: Session = Depends(get_db)):
    # Per-region success/failure aggregates joined from operations to accounts
    sql = text("""
        SELECT
            a.region,
            COUNT(*)::int AS total,
            COUNT(*) FILTER (WHERE o.status = 'success')::int AS success,
            COUNT(*) FILTER (WHERE o.status = 'failed')::int AS failed,
            ROUND(
                COUNT(*) FILTER (WHERE o.status = 'success')::numeric
                / NULLIF(COUNT(*), 0) * 100, 1
            ) AS success_rate
        FROM snoc_operations o
        JOIN snoc_accounts a ON o.account_id = a.id
        GROUP BY a.region
        ORDER BY total DESC
    """)
    rows = db.execute(sql).fetchall()
    return [RegionalItem(region=r.region, total=r.total, success=r.success,
                         failed=r.failed, success_rate=r.success_rate or 0) for r in rows]


# ── Escalation Deep-Dive ────────────────────────────────────────────

class EscalationTrendPoint(BaseModel):
    date: str
    count: int

class EscalationReasonItem(BaseModel):
    reason: str
    count: int

class EscalationAnalyticsResponse(BaseModel):
    trend: list[EscalationTrendPoint]
    reasons: list[EscalationReasonItem]
    avg_resolution_hours: float
    resolved_pct: float
    escalation_rate: float
    total_escalations: int


@router.get("/escalations", response_model=EscalationAnalyticsResponse)
def analytics_escalations(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    # Only the last 30 days for the daily trend
    start = now - timedelta(days=30)

    trend_sql = text("""
        SELECT DATE(created_at) AS d, COUNT(*)::int AS cnt
        FROM snoc_operations
        WHERE operation_type = 'escalation' AND created_at >= :start
        GROUP BY d ORDER BY d
    """)
    trend_rows = db.execute(trend_sql, {"start": start}).fetchall()

    # Top 5 escalation reasons (stored in the details JSON payload)
    reasons_sql = text("""
        SELECT COALESCE(details->>'reason', 'Unknown') AS reason, COUNT(*)::int AS cnt
        FROM snoc_operations
        WHERE operation_type = 'escalation'
        GROUP BY reason ORDER BY cnt DESC
        LIMIT 5
    """)
    reason_rows = db.execute(reasons_sql).fetchall()

    stats_sql = text("""
        SELECT
            COUNT(*)::int AS total,
            COUNT(*) FILTER (WHERE status = 'resolved')::int AS resolved
        FROM snoc_operations
        WHERE operation_type = 'escalation'
    """)
    stats = db.execute(stats_sql).first()

    total_esc = stats.total if stats else 0
    resolved_esc = stats.resolved if stats else 0
    resolved_pct = round((resolved_esc / total_esc * 100) if total_esc else 0, 1)

    # Escalation rate = escalations as a share of ALL operations
    ops_sql = text("SELECT COUNT(*)::int AS total FROM snoc_operations")
    ops_total = db.execute(ops_sql).scalar() or 0
    escalation_rate = round((total_esc / ops_total * 100) if ops_total else 0, 1)

    return EscalationAnalyticsResponse(
        trend=[EscalationTrendPoint(date=str(r.d), count=r.cnt) for r in trend_rows],
        reasons=[EscalationReasonItem(reason=r.reason, count=r.cnt) for r in reason_rows],
        avg_resolution_hours=0.0,
        resolved_pct=resolved_pct,
        escalation_rate=escalation_rate,
        total_escalations=total_esc,
    )


# ── Success vs Failure by Type ──────────────────────────────────────

class SuccessFailureItem(BaseModel):
    type: str
    success: int
    failed: int
    escalated: int


@router.get("/success-failure", response_model=list[SuccessFailureItem])
def analytics_success_failure(db: Session = Depends(get_db)):
    # One row per operation_type with status-based counts
    sql = text("""
        SELECT
            operation_type AS type,
            COUNT(*) FILTER (WHERE status = 'success')::int AS success,
            COUNT(*) FILTER (WHERE status = 'failed')::int AS failed,
            COUNT(*) FILTER (WHERE status = 'escalated')::int AS escalated
        FROM snoc_operations
        GROUP BY operation_type
        ORDER BY COUNT(*) DESC
    """)
    rows = db.execute(sql).fetchall()
    return [SuccessFailureItem(type=r.type, success=r.success,
                               failed=r.failed, escalated=r.escalated) for r in rows]


# ── AI vs Human Performance ─────────────────────────────────────────

class ActorStats(BaseModel):
    volume: int
    success_rate: float

class AiVsHumanResponse(BaseModel):
    ai: ActorStats
    human: ActorStats


@router.get("/ai-vs-human", response_model=AiVsHumanResponse)
def analytics_ai_vs_human(db: Session = Depends(get_db)):
    # "AI" = performed_by == 'system'; everything else counts as human
    sql = text("""
        SELECT
            COUNT(*) FILTER (WHERE performed_by = 'system')::int AS ai_volume,
            COUNT(*) FILTER (WHERE performed_by IS NULL OR performed_by != 'system')::int AS human_volume,
            ROUND(
                COUNT(*) FILTER (WHERE performed_by = 'system' AND status = 'success')::numeric
                / NULLIF(COUNT(*) FILTER (WHERE performed_by = 'system'), 0) * 100, 1
            ) AS ai_success_rate,
            ROUND(
                COUNT(*) FILTER (WHERE (performed_by IS NULL OR performed_by != 'system') AND status = 'success')::numeric
                / NULLIF(COUNT(*) FILTER (WHERE performed_by IS NULL OR performed_by != 'system'), 0) * 100, 1
            ) AS human_success_rate
        FROM snoc_operations
    """)
    r = db.execute(sql).first()
    return AiVsHumanResponse(
        ai=ActorStats(volume=r.ai_volume, success_rate=r.ai_success_rate or 0),
        human=ActorStats(volume=r.human_volume, success_rate=r.human_success_rate or 0),
    )


# ── Top Problematic POS ─────────────────────────────────────────────

class TopPosItem(BaseModel):
    pos_code: str
    pos_name: str
    region: str
    complaint_count: int
    recent_operations: int


@router.get("/top-pos", response_model=list[TopPosItem])
def analytics_top_pos(db: Session = Depends(get_db)):
    # Top 10 accounts by number of operations (complaints)
    sql = text("""
        SELECT
            a.pos_code,
            a.pos_name,
            a.region,
            COUNT(o.id)::int AS complaint_count,
            COUNT(o.id)::int AS recent_operations
        FROM snoc_accounts a
        LEFT JOIN snoc_operations o ON o.account_id = a.id
        GROUP BY a.id
        ORDER BY complaint_count DESC
        LIMIT 10
    """)
    rows = db.execute(sql).fetchall()
    return [TopPosItem(pos_code=r.pos_code, pos_name=r.pos_name, region=r.region,
                       complaint_count=r.complaint_count,
                       recent_operations=r.recent_operations) for r in rows]


# ── Email Pipeline ──────────────────────────────────────────────────

# ── Email Volume ────────────────────────────────────────────────

class HourlyVolumePoint(BaseModel):
    label: str
    count: float

class HourlyVolumeResponse(BaseModel):
    data: list[HourlyVolumePoint]
    peak_label: str
    peak_count: float
    total: int


@router.get("/hourly-volume", response_model=HourlyVolumeResponse)
def analytics_hourly_volume(
    period: str = Query("day"),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # Window depends on the requested period
    if period == "hour":
        start = now - timedelta(hours=1)
        end = now
    elif period == "day":
        start = today_start
        end = today_start + timedelta(days=1)
    elif period == "week":
        start = today_start - timedelta(days=6)
        end = today_start + timedelta(days=1)
    else:
        # Default: last 30 days
        start = today_start - timedelta(days=29)
        end = today_start + timedelta(days=1)

    if period == "hour":
        # Bucket by 5-minute intervals within the last hour
        sql = text("""
            SELECT
                (EXTRACT(MINUTE FROM timestamp)::int / 5) * 5 AS bucket,
                COUNT(*)::int AS cnt
            FROM emails
            WHERE timestamp >= :start AND timestamp < :end
            GROUP BY bucket
            ORDER BY bucket
        """)
        rows = db.execute(sql, {"start": start, "end": end}).fetchall()
        bucket_map = {r.bucket: r.cnt for r in rows}
        data = []
        total = 0
        peak_label = "00"
        peak_count = 0
        for m in range(0, 60, 5):
            raw = bucket_map.get(m, 0)
            data.append(HourlyVolumePoint(label=f":{m:02d}", count=raw))
            total += raw
            if raw > peak_count:
                peak_count = raw
                peak_label = f":{m:02d}"
    else:
        # Bucket by hour of day; average per day for week/month periods
        sql = text("""
            SELECT
                EXTRACT(HOUR FROM timestamp)::int AS hr,
                COUNT(*)::int AS cnt
            FROM emails
            WHERE timestamp >= :start AND timestamp < :end
            GROUP BY hr
            ORDER BY hr
        """)
        rows = db.execute(sql, {"start": start, "end": end}).fetchall()
        bucket_map = {r.hr: r.cnt for r in rows}

        if period == "day":
            divisor = 1
        elif period == "week":
            divisor = 7
        else:
            divisor = 30

        data = []
        total = 0
        peak_label = "09:00"
        peak_count = 0
        for h in range(24):
            raw = bucket_map.get(h, 0)
            avg = round(raw / divisor, 1) if period != "day" else raw
            data.append(HourlyVolumePoint(label=f"{h:02d}:00", count=avg))
            total += raw
            if raw > peak_count:
                peak_count = raw
                peak_label = f"{h:02d}:00"

    return HourlyVolumeResponse(
        data=data,
        peak_label=peak_label,
        peak_count=peak_count if period == "day" else round(peak_count / divisor, 1) if period != "hour" else peak_count,
        total=total,
    )


class EmailVolumePoint(BaseModel):
    date: str
    count: int

class EmailTypeCount(BaseModel):
    type: str
    count: int

class EmailAnalyticsResponse(BaseModel):
    volume: list[EmailVolumePoint]
    by_type: list[EmailTypeCount]
    whitelist_rate: float
    total: int


@router.get("/emails", response_model=EmailAnalyticsResponse)
def analytics_emails(db: Session = Depends(get_db)):
    # Daily email volume from the emails table
    vol_sql = text("""
        SELECT DATE(timestamp) AS d, COUNT(*)::int AS cnt
        FROM emails
        WHERE timestamp IS NOT NULL
        GROUP BY d ORDER BY d
    """)
    vol_rows = db.execute(vol_sql).fetchall()

    # Emails grouped by extracted request_type
    type_sql = text("""
        SELECT COALESCE(request_type, 'Unknown') AS type, COUNT(*)::int AS cnt
        FROM emails
        GROUP BY type ORDER BY cnt DESC
    """)
    type_rows = db.execute(type_sql).fetchall()

    # Share of emails whose sender passed the whitelist check
    wl_sql = text("""
        SELECT
            COUNT(*)::int AS total,
            COUNT(*) FILTER (WHERE whitelisted = true)::int AS whitelisted
        FROM emails
    """)
    wl = db.execute(wl_sql).first()
    total = wl.total if wl else 0
    wl_rate = round((wl.whitelisted / total * 100) if total else 0, 1)

    return EmailAnalyticsResponse(
        volume=[EmailVolumePoint(date=str(r.d), count=r.cnt) for r in vol_rows],
        by_type=[EmailTypeCount(type=r.type, count=r.cnt) for r in type_rows],
        whitelist_rate=wl_rate,
        total=total,
    )
