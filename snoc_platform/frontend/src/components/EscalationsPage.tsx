import { useMemo, useState, useEffect, useCallback } from "react";
import { AlertTriangle, Clock, CheckCircle2, Search, Download, ShieldAlert, SearchX, ChevronUp, ChevronDown, UserCheck, Eye, CheckCircle, RefreshCw, Copy } from "lucide-react";
import { Skeleton } from "./Skeleton";
import { Pagination } from "./Pagination";
import { escalateApi, type EscalationItem } from "../api/escalate";
import { useAuth } from "../context/AuthContext";

// Numeric ordering so priority can be sorted (high < medium < low)
const PRIORITY_ORDER: Record<string, number> = { high: 0, medium: 1, low: 2 };

// Dot/badge/label styles per priority and per escalation status
const PRIORITY_STYLE: Record<string, { dot: string; bg: string; label: string }> = {
  high: { dot: "bg-[#DC2626]", bg: "bg-[#FEE2E2]", label: "High" },
  medium: { dot: "bg-[#F59E0B]", bg: "bg-[#FEF3C7]", label: "Medium" },
  low: { dot: "bg-[#16A34A]", bg: "bg-[#DCFCE7]", label: "Low" },
};

const STATUS_STYLE: Record<string, { bg: string; text: string; label: string }> = {
  pending: { bg: "bg-[#F3F4F6]", text: "text-[#6B7280]", label: "Pending" },
  in_review: { bg: "bg-[#DBEAFE]", text: "text-[#2563EB]", label: "In Review" },
  resolved: { bg: "bg-[#DCFCE7]", text: "text-[#16A34A]", label: "Resolved" },
  escalated: { bg: "bg-[#FEE2E2]", text: "text-[#DC2626]", label: "Escalated" },
};

const STAT_CARD_CONFIG = [
  { label: "Total Escalations", key: "total", icon: AlertTriangle, delta: "", up: true },
  { label: "Pending", key: "pending", icon: Clock, delta: "+8.2%", up: true },
  { label: "In Review", key: "inReview", icon: UserCheck, delta: "+15.3%", up: true },
  { label: "Resolved Today", key: "resolvedToday", icon: CheckCircle2, delta: "-2.1%", up: false },
] as const;

// Request types used in the Type filter dropdown
const TYPES = ["Unlock Account", "OTP Update", "VPN Access", "Password Reset"];

interface Column {
  key: string;
  label: string;
  sortable?: boolean;
}

const COLUMNS: Column[] = [
  { key: "priority", label: "", sortable: false },
  { key: "posCode", label: "POS Code", sortable: true },
  { key: "requestId", label: "Email ID", sortable: false },
  { key: "type", label: "Type", sortable: true },
  { key: "reason", label: "Reason", sortable: false },
  { key: "escalatedAt", label: "Escalated At", sortable: true },
  { key: "elapsed", label: "Elapsed", sortable: false },
  { key: "status", label: "Status", sortable: true },
  { key: "assignedTo", label: "Assigned", sortable: false },
  { key: "actions", label: "Actions", sortable: false },
];

// Up/down chevron showing the active sort column and direction (muted when inactive)
function SortIcon({ column, sortConfig }: { column: string; sortConfig: { key: string; direction: "asc" | "desc" } }) {
  if (sortConfig.key !== column) {
    return <span className="ml-1" style={{ color: "var(--text-muted)", opacity: 0.5 }}><ChevronUp size={12} /></span>;
  }
  return (
    <span className="ml-1" style={{ color: "var(--title)" }}>
      {sortConfig.direction === "asc" ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
    </span>
  );
}

interface EscalationDetailModalProps {
  escalation: Escalation;
  onClose: () => void;
  onAssign: (id: string) => void;
  onResolve: (id: string) => void;
}

// Detail modal for one escalation: metadata grid, reason/notes, and the Assign/Resolve
// actions; Resolve is only offered once the ticket is assigned to someone
function EscalationDetailModal({ escalation, onClose, onAssign, onResolve }: EscalationDetailModalProps) {
  const ps = PRIORITY_STYLE[escalation.priority];
  const ss = STATUS_STYLE[escalation.status];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center" onClick={onClose}>
      <div className="absolute inset-0 bg-black/50" />
      <div
        className="relative rounded-2xl shadow-xl w-full max-w-lg mx-4 overflow-hidden"
        style={{ backgroundColor: "var(--card)" }}
        onClick={(e) => e.stopPropagation()}
        onKeyDown={(e) => e.key === "Escape" && onClose()}
        tabIndex={0}
      >
        <div className="px-6 py-5 flex items-center justify-between" style={{ borderBottom: "1px solid var(--border)" }}>
          <div className="flex items-center gap-3">
            <ShieldAlert size={20} className="text-[#C60000]" />
            <span className="text-[16px] font-semibold" style={{ color: "var(--text)" }}>{escalation.id}</span>
            <span className={`text-[11px] font-medium px-2 py-0.5 rounded-full ${ss.bg} ${ss.text}`}>{ss.label}</span>
          </div>
          <button
            onClick={onClose}
            className="size-7 rounded-md flex items-center justify-center transition-colors cursor-pointer text-sm"
            style={{ border: "1px solid var(--border)", color: "var(--title)" }}
            onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
            onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
          >✕</button>
        </div>
        <div className="px-6 py-5 space-y-4 max-h-[60vh] overflow-y-auto">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <p className="text-[11px] uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>Email ID</p>
              <button
                onClick={() => navigator.clipboard.writeText(escalation.requestId)}
                className="flex items-center gap-1.5 text-[14px] font-medium transition-colors cursor-pointer"
                style={{ color: "var(--text)" }}
              >
                {escalation.requestId}
                <Copy size={13} />
              </button>
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>POS Code</p>
              <p className="text-[14px] font-medium" style={{ color: "var(--text)" }}>{escalation.posCode}</p>
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>Type</p>
              <p className="text-[14px] font-medium" style={{ color: "var(--text)" }}>{escalation.type}</p>
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>Priority</p>
              <div className="flex items-center gap-1.5 mt-0.5">
                <span className={`size-2 rounded-full ${ps.dot}`} />
                <span className={`text-[12px] font-medium px-1.5 py-0.5 rounded ${ps.bg}`}>{ps.label}</span>
              </div>
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>Escalated At</p>
              <p className="text-[14px] font-medium" style={{ color: "var(--text)" }}>{escalation.escalatedAt}</p>
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>Elapsed</p>
              <p className="text-[14px] font-medium" style={{ color: "var(--text)" }}>{escalation.elapsed}</p>
            </div>
            <div className="col-span-2">
              <p className="text-[11px] uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>Assigned To</p>
              <p className="text-[14px] font-medium" style={{ color: "var(--text)" }}>{escalation.assignedTo || "Unassigned"}</p>
            </div>
          </div>
          <div>
            <p className="text-[11px] uppercase tracking-wide mb-1" style={{ color: "var(--text-muted)" }}>Reason for Escalation</p>
            <div className="rounded-lg p-3" style={{ backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }}>
              <p className="text-[13px]" style={{ color: "var(--text)" }}>{escalation.reason}</p>
            </div>
          </div>
          {escalation.notes && (
            <div>
              <p className="text-[11px] uppercase tracking-wide mb-1" style={{ color: "var(--text-muted)" }}>Notes</p>
              <div className="rounded-lg p-3" style={{ backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }}>
                <p className="text-[13px]" style={{ color: "var(--text)" }}>{escalation.notes}</p>
              </div>
            </div>
          )}
          <div className="flex gap-3 pt-2">
            {escalation.status !== "resolved" && (
              <button
                onClick={() => onAssign(escalation.id)}
                className="flex-1 flex items-center justify-center gap-2 border rounded-lg px-4 py-2.5 text-[14px] font-medium transition-all cursor-pointer"
                style={{ borderColor: "var(--title)", color: "var(--title)" }}
                onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
                onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
              >
                <UserCheck size={15} />
                {escalation.assignedTo && escalation.assignedTo !== "workflow" ? "Reassign" : "Assign to Me"}
              </button>
            )}
            {escalation.status !== "resolved" && escalation.assignedTo && escalation.assignedTo !== "workflow" && (
              <button
                onClick={() => onResolve(escalation.id)}
                className="flex-1 flex items-center justify-center gap-2 border border-[#16A34A] rounded-lg px-4 py-2.5 text-[14px] font-medium text-[#16A34A] transition-all hover:bg-[#DCFCE7] cursor-pointer"
              >
                <CheckCircle size={15} />
                Resolve
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

// Frontend-shaped escalation model after mapping from the backend API response
interface Escalation {
  id: string;
  requestId: string;
  posCode: string;
  type: string;
  reason: string;
  priority: "high" | "medium" | "low";
  escalatedAt: string;
  elapsed: string;
  status: "pending" | "in_review" | "resolved" | "escalated";
  assignedTo: string | null;
  notes?: string;
}

// Maps a backend escalation item to the frontend model: infers priority and request
// type from the details, computes elapsed time, and normalizes the status
function mapBackendToFrontend(item: EscalationItem): Escalation {
  const details = (item.details || {}) as Record<string, unknown>;
  const elapsed = calculateElapsed(item.created_at);
  const priority = inferPriority(details);
  const type = inferType((details.operation_type as string) || item.operation_type);

  return {
    id: item.id,
    requestId: item.email_id || "N/A",
    posCode: item.pos_code || "N/A",
    type,
    reason: item.reason || "No reason provided",
    priority,
    escalatedAt: formatDate(item.created_at),
    elapsed,
    status: mapStatus(item.status),
    assignedTo: item.performed_by,
    notes: details.notes as string | undefined,
  };
}

// Human duration since creation: "5d", "3h", or "12m" (never 0m)
function calculateElapsed(createdAt: string): string {
  const created = new Date(createdAt);
  const now = new Date();
  const diffMs = now.getTime() - created.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMins / 60);
  const diffDays = Math.floor(diffHours / 24);

  if (diffDays > 0) return `${diffDays}d`;
  if (diffHours > 0) return `${diffHours}h`;
  return `${Math.max(1, diffMins)}m`;
}

function formatDate(dateStr: string): string {
  const date = new Date(dateStr);
  return date.toLocaleDateString("en-GB", { day: "2-digit", month: "2-digit", year: "numeric" }) + " " +
    date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
}

// Backend status string -> frontend status union (anything unknown becomes "pending")
function mapStatus(status: string): "pending" | "in_review" | "resolved" | "escalated" {
  switch (status) {
    case "escalated": return "escalated";
    case "in_review": return "in_review";
    case "resolved": return "resolved";
    default: return "pending";
  }
}

// Priority heuristic from the escalation details: explicit failure or >=2 retries = high,
// 1 retry = medium, otherwise low
function inferPriority(details: Record<string, unknown>): "high" | "medium" | "low" {
  const retryCount = details.retry_count as number | undefined;
  const hasFailed = details.failed === true;
  if (hasFailed || (retryCount !== undefined && retryCount >= 2)) return "high";
  if (retryCount !== undefined && retryCount >= 1) return "medium";
  return "low";
}

// Maps the backend operation_type to a human request-type label
function inferType(operationType: string): string {
  switch (operationType) {
    case "unlock": return "Unlock Account";
    case "otp": return "OTP Update";
    case "vpn": return "VPN Access";
    case "password_reset": return "Password Reset";
    default: return operationType.charAt(0).toUpperCase() + operationType.slice(1);
  }
}

// Escalations page: pending tickets list with search/filters/sort, detail modal with
// Assign/Resolve actions, and CSV export
export function EscalationsPage() {
  const { user } = useAuth();
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [escalations, setEscalations] = useState<Escalation[]>([]);
  const [filters, setFilters] = useState({ search: "", status: "all", priority: "all", type: "all", dateRange: "all" as "all" | "today" | "7days" | "30days" | "custom", customFrom: "", customTo: "" });
  const [page, setPage] = useState(1);
  const [sortConfig, setSortConfig] = useState<{ key: string; direction: "asc" | "desc" }>({ key: "escalatedAt", direction: "desc" });
  const [selectedEscalation, setSelectedEscalation] = useState<Escalation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  // Fetch escalations from the API. Only the status filter is applied server-side;
  // the remaining filters (search/priority/type/date) run client-side below
  const fetchEscalations = useCallback(async () => {
    try {
      setError(null);
      let statusFilter: string[] | undefined;
      if (filters.status !== "all") {
        const statusMap: Record<string, string> = {
          escalated: "escalated",
          in_review: "in_review",
          resolved: "resolved",
        };
        statusFilter = [statusMap[filters.status]].filter(Boolean) as string[];
      }
      console.log('[fetchEscalations] filters.status:', filters.status, 'statusFilter:', statusFilter);
      const data = await escalateApi.getList(statusFilter);
      console.log('[fetchEscalations] Got data:', data.length, 'items');
      const mapped = data.map(mapBackendToFrontend);
      console.log('[fetchEscalations] Mapped statuses:', mapped.map(e => e.status));
      setEscalations(mapped);
    } catch (err) {
      console.error("Failed to fetch escalations:", err);
      setError("Failed to load escalations. Please try again.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [filters.status]);

  useEffect(() => {
    fetchEscalations();
  }, [fetchEscalations]);

  // Copy the request id to the clipboard with a temporary checkmark (textarea fallback)
  const handleCopy = async (id: string) => {
    try {
      await navigator.clipboard.writeText(id);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1500);
    } catch {
      // fallback
      const ta = document.createElement("textarea");
      ta.value = id;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1500);
    }
  };

  const handleSort = (key: string) => {
    setSortConfig((prev) => ({
      key,
      direction: prev.key === key && prev.direction === "asc" ? "desc" : "asc",
    }));
  };

  const stats = useMemo(() => {
    const total = escalations.length;
    const pending = escalations.filter((e) => e.status === "pending").length;
    const inReview = escalations.filter((e) => e.status === "in_review").length;
    const resolvedToday = escalations.filter((e) => e.status === "resolved").length;
    return { total, pending, inReview, resolvedToday };
  }, [escalations]);

  // Assign the escalation to the current user and move it to in_review (optimistic update)
  const handleAssign = async (id: string) => {
    const email = user?.email || "admin@snoc.dz";
    try {
      await escalateApi.assign(id);
    } catch (err) {
      console.error("Failed to assign:", err);
    }
    setEscalations((prev) => prev.map((e) =>
      e.id === id ? { ...e, assignedTo: email, status: (e.status === "pending" || e.status === "escalated") ? "in_review" as const : e.status } : e
    ));
    setSelectedEscalation((prev) => prev?.id === id ? { ...prev, assignedTo: email, status: (prev.status === "pending" || prev.status === "escalated") ? "in_review" as const : prev.status } : prev);
  };

  // Mark the escalation resolved via the API (optimistic local update)
  const handleResolve = async (id: string) => {
    try {
      await escalateApi.resolve(id);
    } catch (err) {
      console.error("Failed to resolve:", err);
    }
    setEscalations((prev) => prev.map((e) => e.id === id ? { ...e, status: "resolved" as const } : e));
    setSelectedEscalation((prev) => prev?.id === id ? { ...prev, status: "resolved" as const } : prev);
  };

  // Client-side search/priority/type/status/date filtering + column sorting.
  // Custom date ranges set the "to" bound to the end of the day (23:59:59.999)
  const filtered = useMemo(() => {
    let result = escalations.filter((e) => {
      const q = filters.search.toLowerCase();
      const matchesSearch = !q || e.posCode.toLowerCase().includes(q) || e.id.toLowerCase().includes(q) || e.requestId.toLowerCase().includes(q) || e.reason.toLowerCase().includes(q);
      const matchesPriority = filters.priority === "all" || e.priority === filters.priority;
      const matchesType = filters.type === "all" || e.type === filters.type;
      const matchesStatus = filters.status === "all" || e.status === filters.status;

      let matchesDate = true;
      if (filters.dateRange !== "all") {
        const d = new Date(e.escalatedAt);
        const now = new Date();
        if (filters.dateRange === "today") {
          const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate());
          matchesDate = d >= todayStart;
        } else if (filters.dateRange === "7days") {
          matchesDate = d >= new Date(now.getTime() - 7 * 86400000);
        } else if (filters.dateRange === "30days") {
          matchesDate = d >= new Date(now.getTime() - 30 * 86400000);
        } else if (filters.dateRange === "custom") {
          if (filters.customFrom) matchesDate = d >= new Date(filters.customFrom);
          if (filters.customTo) {
            const to = new Date(filters.customTo);
            to.setHours(23, 59, 59, 999);
            matchesDate = matchesDate && d <= to;
          }
        }
      }

      return matchesSearch && matchesPriority && matchesType && matchesStatus && matchesDate;
    });

    result.sort((a, b) => {
      let comparison = 0;
      switch (sortConfig.key) {
        case "posCode": comparison = a.posCode.localeCompare(b.posCode); break;
        case "type": comparison = a.type.localeCompare(b.type); break;
        case "escalatedAt": comparison = a.escalatedAt.localeCompare(b.escalatedAt); break;
        case "status": comparison = a.status.localeCompare(b.status); break;
        case "priority": comparison = PRIORITY_ORDER[a.priority] - PRIORITY_ORDER[b.priority]; break;
      }
      return sortConfig.direction === "asc" ? comparison : -comparison;
    });

    return result;
  }, [escalations, filters, sortConfig]);

  return (
    <div>
      <div className="flex flex-col gap-6 max-w-[1400px]">
        {loading ? (
          <>
            <div className="flex flex-wrap gap-4">
              {[...Array(4)].map((_, i) => (
                <div key={i} className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-4 flex items-center gap-4 flex-1 min-w-[220px]" style={{ backgroundColor: "var(--card)" }}>
                  <Skeleton className="w-[55px] h-[55px] rounded-full" />
                  <div className="flex flex-col gap-2 flex-1">
                    <Skeleton className="h-3 w-20" />
                    <Skeleton className="h-7 w-16" />
                    <Skeleton className="h-2.5 w-24" />
                  </div>
                </div>
              ))}
            </div>
            <div className="rounded-[13px] shadow p-4 flex flex-wrap items-end gap-4" style={{ backgroundColor: "var(--card)" }}>
              <div className="flex-1 min-w-[240px]"><Skeleton className="h-10 w-full rounded-lg" /></div>
              <div><Skeleton className="h-3 w-12 mb-1.5" /><Skeleton className="h-10 w-28 rounded-lg" /></div>
              <div><Skeleton className="h-3 w-12 mb-1.5" /><Skeleton className="h-10 w-32 rounded-lg" /></div>
              <div><Skeleton className="h-3 w-12 mb-1.5" /><Skeleton className="h-10 w-36 rounded-lg" /></div>
              <Skeleton className="h-10 w-32 rounded-lg" />
            </div>
            <div className="rounded-[13px] shadow overflow-x-auto" style={{ backgroundColor: "var(--card)" }}>
              <div className="px-5 py-4 flex items-center justify-between" style={{ borderBottom: "1px solid var(--border)" }}>
                <Skeleton className="h-4 w-32" />
                <Skeleton className="h-3 w-48" />
              </div>
              <table className="w-full text-left">
                <thead>
                  <tr style={{ borderBottom: "1px solid var(--border)" }}>
                    {["", "POS Code", "Type", "Reason", "Escalated At", "Elapsed", "Status", "Assigned", "Actions"].map((c) => (
                      <th key={c} className="px-5 py-3"><Skeleton className="h-3 w-16" /></th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                    {[...Array(7)].map((_, i) => (
                    <tr key={i} style={{ borderBottom: "1px solid var(--border)" }}>
                      {[...Array(9)].map((_, j) => (
                        <td key={j} className="px-5 py-4"><Skeleton className="h-4 w-16" /></td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex items-center justify-between mt-4">
              <Skeleton className="h-4 w-48" />
              <div className="flex items-center gap-1.5">
                <Skeleton className="h-8 w-8 rounded-md" />
                {[...Array(5)].map((_, i) => <Skeleton key={i} className="h-8 w-8 rounded-md" />)}
                <Skeleton className="h-8 w-8 rounded-md" />
              </div>
            </div>
          </>
        ) : (
          <>
            {error && (
              <div className="rounded-lg p-4 flex items-center gap-3" style={{ backgroundColor: "var(--error-bg, #FEE2E2)", border: "1px solid var(--error-border, #FECACA)" }}>
                <AlertTriangle size={20} className="text-[#DC2626]" />
                <span style={{ color: "var(--text)" }}>{error}</span>
                <button onClick={fetchEscalations} className="ml-auto px-4 py-2 rounded-lg text-sm font-medium cursor-pointer transition-colors" style={{ border: "1px solid var(--title)", color: "var(--title)" }}>Retry</button>
              </div>
            )}

            <div className="flex flex-wrap gap-4">
              {STAT_CARD_CONFIG.map((k) => {
                const Icon = k.icon;
                const value = stats[k.key as keyof typeof stats];
                return (
                  <div
                    key={k.label}
                    className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-4 flex items-center gap-4 flex-1 min-w-[200px]"
                    style={{ backgroundColor: "var(--card)" }}
                  >
                    <div className="w-[55px] h-[55px] rounded-full flex items-center justify-center shrink-0" style={{ backgroundColor: "var(--icon-bg)" }}>
                      <Icon size={24} color="#56483B" strokeWidth={1.8} />
                    </div>
                    <div className="flex flex-col gap-1">
                      <p className="text-[13px] whitespace-nowrap" style={{ color: "var(--text-muted)" }}>{k.label}</p>
                      <p className="text-[28px] font-semibold leading-none" style={{ color: "var(--text)" }}>{value}</p>
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="rounded-[13px] shadow p-4 flex flex-wrap items-end gap-4" style={{ backgroundColor: "var(--card)" }}>
              <div className="flex-1 min-w-[240px]">
                <div className="flex items-center gap-2 rounded-lg px-5 py-2.5 w-full" style={{ backgroundColor: "var(--input-bg)" }}>
                  <Search size={16} style={{ color: "var(--text-muted)" }} />
                  <input
                    value={filters.search}
                    onChange={(e) => setFilters({ ...filters, search: e.target.value })}
                    placeholder="Search by POS code, request ID..."
                    className="bg-transparent outline-none text-[13px] w-full"
                    style={{ color: "var(--text)" }}
                  />
                </div>
              </div>
              <div>
                <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>Status</label>
                <select
                  value={filters.status}
                  onChange={(e) => { setFilters({ ...filters, status: e.target.value }); setPage(1); }}
                  className="rounded-lg px-5 py-2.5 text-[14px] font-display outline-none transition-all duration-200 cursor-pointer"
                  style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
                >
                  <option value="all">All Status</option>
                  <option value="escalated">Escalated</option>
                  <option value="pending">Pending</option>
                  <option value="in_review">In Review</option>
                  <option value="resolved">Resolved</option>
                </select>
              </div>
              <div>
                <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>Priority</label>
                <select
                  value={filters.priority}
                  onChange={(e) => { setFilters({ ...filters, priority: e.target.value }); setPage(1); }}
                  className="rounded-lg px-5 py-2.5 text-[14px] font-display outline-none transition-all duration-200 cursor-pointer"
                  style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
                >
                  <option value="all">All Priorities</option>
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
              </div>
              <div>
                <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>Type</label>
                <select
                  value={filters.type}
                  onChange={(e) => { setFilters({ ...filters, type: e.target.value }); setPage(1); }}
                  className="rounded-lg px-5 py-2.5 text-[14px] font-display outline-none transition-all duration-200 cursor-pointer"
                  style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
                >
                  <option value="all">All Types</option>
                  {TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>Date Range</label>
                <select
                  value={filters.dateRange}
                  onChange={(e) => { setFilters({ ...filters, dateRange: e.target.value as any }); setPage(1); }}
                  className="rounded-lg px-5 py-2.5 text-[14px] font-display outline-none transition-all duration-200 cursor-pointer"
                  style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
                >
                  <option value="all">All Time</option>
                  <option value="today">Today</option>
                  <option value="7days">Last 7 Days</option>
                  <option value="30days">Last 30 Days</option>
                  <option value="custom">Custom Range</option>
                </select>
              </div>
              {filters.dateRange === "custom" && (
                <>
                  <div>
                    <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>From</label>
                    <input
                      type="date"
                      value={filters.customFrom}
                      onChange={(e) => { setFilters({ ...filters, customFrom: e.target.value }); setPage(1); }}
                      max={new Date().toISOString().slice(0, 10)}
                      className="rounded-lg px-4 py-2.5 text-[13px] font-display outline-none transition-all duration-200 cursor-pointer"
                      style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
                    />
                  </div>
                  <div>
                    <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>To</label>
                    <input
                      type="date"
                      value={filters.customTo}
                      onChange={(e) => { setFilters({ ...filters, customTo: e.target.value }); setPage(1); }}
                      min={filters.customFrom || undefined}
                      max={new Date().toISOString().slice(0, 10)}
                      className="rounded-lg px-4 py-2.5 text-[13px] font-display outline-none transition-all duration-200 cursor-pointer"
                      style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
                    />
                  </div>
                </>
              )}
              <button
                onClick={() => {
                  const header = "Escalation ID,Request ID,POS Code,Type,Reason,Priority,Status,Escalated,Elapsed,Assigned To\n";
                  const rows = filtered.map((e) => `${e.id},${e.requestId},${e.posCode},${e.type},"${e.reason}",${e.priority},${e.status},${e.escalatedAt},${e.elapsed},${e.assignedTo || ""}`).join("\n");
                  const blob = new Blob([header + rows], { type: "text/csv" });
                  const url = URL.createObjectURL(blob);
                  const link = document.createElement("a");
                  link.href = url; link.download = "escalations.csv"; link.click();
                  URL.revokeObjectURL(url);
                }}
                className="flex items-center gap-2 rounded-lg px-5 py-2.5 text-[14px] font-display font-medium transition-all duration-200 cursor-pointer"
                style={{ border: "1px solid var(--title)", color: "var(--title)" }}
                onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
                onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
              >
                <Download size={15} />
                Export CSV
              </button>
              <button
                onClick={() => { setRefreshing(true); fetchEscalations(); }}
                disabled={refreshing}
                className="flex items-center gap-2 rounded-lg px-5 py-2.5 text-[14px] font-display font-medium transition-all duration-200 cursor-pointer"
                style={{ border: "1px solid var(--title)", color: "var(--title)" }}
                onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
                onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
              >
                <RefreshCw size={15} className={refreshing ? "animate-spin" : ""} />
                Refresh
              </button>
            </div>

            <div className="rounded-[13px] shadow overflow-x-auto" style={{ backgroundColor: "var(--card)" }}>
              {filtered.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-16 px-4">
                  <div className="size-12 rounded-full flex items-center justify-center mb-4" style={{ backgroundColor: "var(--icon-bg)" }}>
                    <SearchX size={22} style={{ color: "var(--text-muted)" }} />
                  </div>
                  <p className="text-[15px] font-display font-semibold" style={{ color: "var(--text)" }}>No escalations match your filters</p>
                  <p className="text-[13px] mt-1" style={{ color: "var(--text-muted)" }}>Try adjusting your search or filter criteria</p>
                  <button onClick={() => setFilters({ search: "", status: "all", priority: "all", type: "all", dateRange: "all", customFrom: "", customTo: "" })} className="mt-4 px-4 py-2 rounded-lg text-[13px] font-display font-medium transition-colors cursor-pointer" style={{ border: "1px solid var(--border)", color: "var(--title)" }}
                    onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
                    onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}>Clear all filters</button>
                </div>
              ) : (
                <table className="w-full text-left">
                  <thead>
                    <tr style={{ borderBottom: "1px solid var(--border)" }}>
                      {COLUMNS.map((col) => (
                        <th
                          key={col.key}
                          className={`px-5 py-3 text-[13px] font-display font-medium transition-colors duration-150 ${col.sortable ? "cursor-pointer select-none" : ""}`}
                          style={{ color: "var(--text)" }}
                          onClick={() => col.sortable && handleSort(col.key)}
                        >
                          <div className="flex items-center">
                            {col.label}
                            {col.sortable && <SortIcon column={col.key} sortConfig={sortConfig} />}
                          </div>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {/* Rows for the current page (7 per page); high-priority rows are tinted red */}
                    {filtered.slice((page - 1) * 7, page * 7).map((esc) => {
                      const ps = PRIORITY_STYLE[esc.priority];
                      const ss = STATUS_STYLE[esc.status];
                      return (
                        <tr
                          key={esc.id}
                          className={`transition-colors duration-150 ${esc.priority === "high" ? "bg-[#FEF2F2]/40" : ""}`}
                          style={{ borderBottom: "1px solid var(--border)" }}
                          onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--input-bg)"; }}
                          onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = esc.priority === "high" ? "#FEF2F240" : "transparent"; }}
                        >
                          <td className="px-5 py-4">
                            <span className={`block size-2 rounded-full ${ps.dot}`} />
                          </td>
                          <td className="px-5 py-4 text-[14px] font-display" style={{ color: "var(--text)" }}>{esc.posCode}</td>
                          <td className="px-5 py-4">
                            <button
                              onClick={() => handleCopy(esc.requestId)}
                              className="flex items-center gap-1.5 text-[13px] font-display transition-colors cursor-pointer"
                              style={{ color: "var(--text-muted)" }}
                              onMouseEnter={(e) => { e.currentTarget.style.color = "var(--title)"; }}
                              onMouseLeave={(e) => { e.currentTarget.style.color = "var(--text-muted)"; }}
                            >
                              <span className="truncate max-w-[120px]">{esc.requestId}</span>
                              {copiedId === esc.requestId ? (
                                <CheckCircle size={13} className="text-[#16A34A]" />
                              ) : (
                                <Copy size={13} />
                              )}
                            </button>
                          </td>
                          <td className="px-5 py-4 text-[14px] font-display" style={{ color: "var(--text)" }}>{esc.type}</td>
                          <td className="px-5 py-4 max-w-[200px]">
                            <p className="text-[13px] truncate" style={{ color: "var(--text-muted)" }} title={esc.reason}>{esc.reason}</p>
                          </td>
                          <td className="px-5 py-4 text-[14px] font-display whitespace-nowrap" style={{ color: "var(--text)" }}>{esc.escalatedAt}</td>
                          <td className="px-5 py-4">
                            <span className={`text-[14px] font-display font-medium ${esc.elapsed.includes("h") && parseInt(esc.elapsed) >= 4 ? "text-[#DC2626]" : esc.elapsed.includes("d") ? "text-[#DC2626]" : ""}`} style={{ color: esc.elapsed.includes("h") && parseInt(esc.elapsed) >= 4 ? "#DC2626" : esc.elapsed.includes("d") ? "#DC2626" : "var(--text)" }}>
                              {esc.elapsed}
                            </span>
                          </td>
                          <td className="px-5 py-4">
                            <span className={`text-[12px] font-medium px-2.5 py-1 rounded-full ${ss.bg} ${ss.text}`}>{ss.label}</span>
                          </td>
                          <td className="px-5 py-4">
                            <span className="text-[13px] truncate max-w-[130px] block" style={{ color: "var(--text-muted)" }} title={esc.assignedTo || ""}>
                              {esc.assignedTo || "—"}
                            </span>
                          </td>
                          <td className="px-5 py-4">
                            <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
                              <button
                                onClick={() => setSelectedEscalation(esc)}
                                className="flex items-center gap-1.5 rounded-md px-3 py-1.5 text-[13px] font-display font-medium transition-all duration-200 cursor-pointer"
                                style={{ border: "1px solid var(--border)", color: "var(--title)" }}
                                onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
                                onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
                              >
                                <Eye size={13} />
                                View Details
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}

              <Pagination
                currentPage={page}
                totalPages={Math.ceil(filtered.length / 7)}
                onPageChange={setPage}
                showing={filtered.length}
                total={escalations.length}
              />
            </div>
          </>
        )}
      </div>

      {selectedEscalation && (
        <EscalationDetailModal escalation={selectedEscalation} onClose={() => setSelectedEscalation(null)} onAssign={handleAssign} onResolve={handleResolve} />
      )}
    </div>
  );
}