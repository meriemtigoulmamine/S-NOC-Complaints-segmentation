// ── Shared domain types ──
// Central type definitions shared across pages, API modules, and components.

// POS account as returned by the SNOC backend API.
export interface Account {
  id: string;
  pos_code: string;
  pos_name: string;
  region: string;
  phone?: string;
  email?: string;
  password_hash?: string;
  status: string;
  created_at: string;
  updated_at: string;
  complaint_count: number;
  last_active: string | null;
  owner: string;
}

// Payload for creating a new POS account.
export interface AccountCreate {
  pos_code: string;
  pos_name: string;
  region: string;
  phone?: string;
  email?: string;
  password?: string;
}

export interface VPNRequest {
  pos_code: string;
  pos_name: string;
  region: string;
  phone?: string;
  email?: string;
}

export interface UnlockRequest {
  pos_code: string;
  region: string;
}

export interface OTPRequest {
  pos_code: string;
  otp_number: string;
}

export interface PasswordResetRequest {
  pos_code: string;
}

// Unified response envelope returned by the operation endpoints.
export interface OperationResponse {
  success: boolean;
  message: string;
  account?: Account;
}

// Payload for creating an escalation (human review ticket).
export interface EscalationRequest {
  email_id: string;
  reason: string;
  pos_code?: string;
}

// One audit record of an operation executed on an account.
export interface OperationLog {
  id: string;
  account_id: string;
  operation_type: string;
  details?: Record<string, unknown>;
  performed_by?: string;
  status: string;
  created_at: string;
}

export interface ApiError {
  detail: string;
}

// Count of operations grouped by a dimension (type or region).
export interface OperationTypeCount {
  name: string;
  count: number;
}

// ── Dashboard ──
// KPI numbers shown in the KPI cards (today vs yesterday vs last month).
export interface KpiData {
  emails_today: number;
  ai_success_rate: number;
  operations_today: number;
  pending_escalations: number;
  emails_yesterday: number;
  emails_last_month: number;
  operations_yesterday: number;
  operations_last_month: number;
  success_rate_yesterday: number;
  success_rate_last_month: number;
}

export interface WorkflowHealthItem {
  name: string;
  value: number;
  color: string;
}

export interface WorkflowStage {
  name: string;
  percentage: number;
}

export interface EmailTrendItem {
  date: string;
  count: number;
}

export interface HourlyTrendItem {
  hour: number;
  count: number;
}

export interface InsightItem {
  label: string;
  value: string;
}

// Aggregated payload fetched by the dashboard page (single request).
export interface DashboardData {
  kpis: KpiData;
  workflow_health: WorkflowHealthItem[];
  workflow_timeline: WorkflowStage[];
  email_trend: EmailTrendItem[];
  operations_by_type: OperationTypeCount[];
  recent_activity: OperationLog[];
  insights: InsightItem[];
}

export interface AccountStats {
  total: number;
  unlocked: number;
  locked: number;
}

// Display-friendly account shape used by the POS accounts pages.
export interface POSAccount {
  id: string;
  pos_code: string;
  pos_name: string;
  region: string;
  status: "locked" | "unlocked";
  last_active: string;
  complaint_count: number;
  owner: string;
}

// Camel-cased variant of POSAccount used by some table components.
export interface POSDisplayAccount {
  id: string;
  posCode: string;
  posName: string;
  status: "locked" | "unlocked";
  region: string;
  owner: string;
  complaints: number;
}

// One entry of the SNOC audit trail (who did what, with what result).
export interface SnocLogEntry {
  id: string;
  timestamp: string;
  actor: string | null;
  actor_type: 'ai' | 'human' | 'system';
  action: string;
  target: string | null;
  result: string;
}

export interface ChartDataPoint {
  label: string;
  value: number;
}

// ── Analytics ──
// High-level analytics summary used by the Analytics page.
export interface AnalyticsData {
  ai_resolution_rate: number;
  ai_trend: string;
  avg_response_time: string;
  peak_hour: string;
  total_operations: number;
  escalation_rate: number;
  chart_data: ChartDataPoint[];
  date_range_label: string;
}

export interface RegionalData {
  region: string;
  total: number;
  success: number;
  failed: number;
  success_rate: number;
}

export interface EscalationTrendPoint {
  date: string;
  count: number;
}

export interface EscalationReason {
  reason: string;
  count: number;
}

// Escalation-specific analytics (trend, reasons, resolution stats).
export interface EscalationAnalytics {
  trend: EscalationTrendPoint[];
  reasons: EscalationReason[];
  avg_resolution_hours: number;
  resolved_pct: number;
  escalation_rate: number;
  total_escalations: number;
}

export interface SuccessFailureData {
  type: string;
  success: number;
  failed: number;
  escalated: number;
}

export interface AiVsHumanData {
  ai: { volume: number; success_rate: number };
  human: { volume: number; success_rate: number };
}

export interface TopPosData {
  pos_code: string;
  pos_name: string;
  region: string;
  complaint_count: number;
  recent_operations: number;
}

// Email pipeline analytics (volume over time, distribution by type).
export interface EmailAnalytics {
  volume: { date: string; count: number }[];
  by_type: { type: string; count: number }[];
  whitelist_rate: number;
  total: number;
}

// Hourly volume data for the email volume chart, with peak info.
export interface HourlyVolumeData {
  data: { label: string; count: number }[];
  peak_label: string;
  peak_count: number;
  total: number;
}

// An inbound support email as ingested by the AI pipeline.
export interface EmailRequestItem {
  email_id: string;
  requester_email: string | null;
  subject: string | null;
  body: string | null;
  status: string | null;
  timestamp: string | null;
}

export interface OperationHistory {
  id: string;
  date: string;
  operation: string;
  status: "success" | "failed" | "pending";
  performed_by: string;
  details?: string;
}

// ── Workflow logs ──
// One structured log record emitted by a LangGraph workflow node.
export interface WorkflowLogEntry {
  timestamp: string;
  workflow_id: string;
  email_id: string;
  node: string;
  action: string;
  status: string;
  duration_ms?: number;
  message: string;
  details?: Record<string, unknown>;
}

// Generic paginated envelope: a slice of items plus the total count.
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
}

// ── Notifications & system status ──
// A notification shown in the bell/notification panel.
export interface Notification {
  id: string;
  title: string;
  message: string;
  time: string;
  read: boolean;
  type: 'escalation' | 'failure' | 'success' | 'info';
  severity: 'high' | 'medium' | 'low';
}

// Overall health of the platform components (backend, DB, agent, ingestion).
export interface SystemStatus {
  backend: "healthy" | "degraded" | "down";
  database: "connected" | "disconnected";
  agent_active: boolean;
  ingestion_active: boolean;
  last_operation: string | null;
  timestamp: string;
}

// One component displayed as a status dot in the top bar.
export interface SystemStatusComponent {
  id: string;
  label: string;
  status: "healthy" | "degraded" | "down" | "active" | "inactive";
  tooltip: string;
}