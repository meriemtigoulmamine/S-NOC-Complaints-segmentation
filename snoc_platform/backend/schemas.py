"""
Pydantic request/response schemas for the SNOC backend API.

Defines the contracts for accounts, operations, dashboard KPIs, workflow
logs, notifications, system status, and chat.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


# ── Account Schemas ────────────────────────────────────────────────────

class AccountCreate(BaseModel):
    # Payload for POST /api/accounts/ ; password is optional
    pos_code: str
    pos_name: str
    region: str
    phone: Optional[str] = None
    email: Optional[str] = None
    password: Optional[str] = None


class AccountResponse(BaseModel):
    # from_attributes: build directly from SQLAlchemy SNOCAccount objects
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pos_code: str
    pos_name: str
    region: str
    phone: Optional[str]
    email: Optional[str]
    password_hash: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime

    # computed fields
    complaint_count: int = 0
    last_active: Optional[datetime] = None
    owner: str = ""


# ── Operation Schemas ──────────────────────────────────────────────────

class VPNRequest(BaseModel):
    pos_code: str
    pos_name: str
    region: str
    phone: Optional[str] = None
    email: Optional[str] = None


class UnlockRequest(BaseModel):
    pos_code: str
    region: str


class OTPRequest(BaseModel):
    pos_code: str
    otp_number: str


class PasswordResetRequest(BaseModel):
    pos_code: str
    email: Optional[str] = None


class OperationResponse(BaseModel):
    # Uniform envelope returned by all operation endpoints
    success: bool
    message: str
    account: Optional[AccountResponse] = None


class EscalationRequest(BaseModel):
    email_id: str
    reason: str
    pos_code: Optional[str] = None


class OperationLogResponse(BaseModel):
    # Audit-log entry as returned by the operations/dashboard endpoints
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    account_id: Optional[UUID]
    operation_type: str
    details: Optional[dict]
    performed_by: Optional[str]
    status: str
    created_at: datetime


# ── Dashboard Schemas ───────────────────────────────────────────────────


class KpiComparison(BaseModel):
    yesterday: int
    last_month: int


class KpiResponse(BaseModel):
    # KPIs shown on the dashboard header cards; *_yesterday / *_last_month
    # enable comparison deltas in the UI
    emails_today: int
    ai_success_rate: float
    operations_today: int
    pending_escalations: int
    emails_yesterday: int = 0
    emails_last_month: int = 0
    operations_yesterday: int = 0
    operations_last_month: int = 0
    success_rate_yesterday: float = 0.0
    success_rate_last_month: float = 0.0


class OperationTypeCount(BaseModel):
    # name/count pair used for bar charts (operations by type or region)
    name: str
    count: int


class WorkflowStage(BaseModel):
    name: str
    percentage: float


class WorkflowHealthItem(BaseModel):
    name: str
    value: float
    color: str


class EmailTrendItem(BaseModel):
    date: str
    count: int


class HourlyTrendItem(BaseModel):
    hour: int
    count: int


class InsightItem(BaseModel):
    label: str
    value: str


class DashboardResponse(BaseModel):
    # Aggregated payload for the dashboard "full" endpoint
    kpis: KpiResponse
    workflow_health: list[WorkflowHealthItem]
    workflow_timeline: list[WorkflowStage]
    email_trend: list[EmailTrendItem]
    operations_by_type: list[OperationTypeCount]
    recent_activity: list[OperationLogResponse]
    insights: list[InsightItem]


class EscalationResponse(BaseModel):
    # Escalation alert as exposed by the escalate router
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    account_id: Optional[UUID] = None
    operation_type: str
    details: Optional[dict]
    performed_by: Optional[str]
    status: str
    created_at: datetime
    pos_code: Optional[str] = None
    reason: Optional[str] = None
    email_id: Optional[str] = None


class AccountStatsResponse(BaseModel):
    total: int
    unlocked: int
    locked: int


class WorkflowLogEntry(BaseModel):
    # One JSONL workflow log line, parsed into structured fields
    timestamp: str = ""
    workflow_id: str = ""
    email_id: str = ""
    node: str = ""
    action: str = ""
    status: str = ""
    duration_ms: Optional[int] = None
    message: str = ""
    details: Optional[dict] = None


class PaginatedWorkflowLogs(BaseModel):
    items: list[WorkflowLogEntry]
    total: int


class NotificationResponse(BaseModel):
    id: str
    title: str
    message: str
    time: str
    read: bool
    type: str
    severity: str


class NotificationCreate(BaseModel):
    title: str
    message: str
    type: str = "info"
    severity: str = "low"
    operation_id: Optional[str] = None


class MarkNotificationsReadRequest(BaseModel):
    notification_ids: Optional[list[str]] = None  # None = mark all as read


class SystemStatusResponse(BaseModel):
    # Health status consumed by the frontend status card
    backend: str  # "healthy" | "degraded" | "down"
    database: str  # "connected" | "disconnected"
    agent_active: bool
    ingestion_active: bool
    last_operation: Optional[str] = None
    timestamp: str
    database_latency_ms: Optional[float] = None
    operations_last_hour: Optional[int] = None


# ── Chat Schemas ────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant" | "system"
    content: str


class ChatConversation(BaseModel):
    id: str
    messages: list[ChatMessage]
    created_at: datetime
