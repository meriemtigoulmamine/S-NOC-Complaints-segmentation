import { useMemo, useState, useEffect, useCallback } from "react";
import { Mail, Clock, CheckCircle2, Search, Download, SearchX, ChevronUp, ChevronDown, Eye, RefreshCw, Inbox, AlertTriangle } from "lucide-react";
import { Skeleton } from "./Skeleton";
import { Pagination } from "./Pagination";
import { emailsApi } from "../api/emails";
import { useAutoRefresh } from "../context/AutoRefreshContext";
import type { EmailRequestItem } from "../types";

// Tailwind classes and labels per email workflow status (both "received" and "new" map to New)
const STATUS_STYLE: Record<string, { bg: string; text: string; label: string }> = {
  received: { bg: "bg-[#FDE8E8]", text: "text-[#E02424]", label: "New" },
  new: { bg: "bg-[#FDE8E8]", text: "text-[#E02424]", label: "New" },
  processing: { bg: "bg-[#FDF6B2]", text: "text-[#8E4B10]", label: "In Progress" },
  awaiting_reply: { bg: "bg-[#E1EFFE]", text: "text-[#1E40AF]", label: "Awaiting Reply" },
  escalated: { bg: "bg-[#F3E8FF]", text: "text-[#7C3AED]", label: "Escalated" },
  completed: { bg: "bg-[#DEF7EC]", text: "text-[#03543F]", label: "Resolved" },
  failed: { bg: "bg-[#FDE8E8]", text: "text-[#9B1C1C]", label: "Failed" },
};

// Config for the five summary stat cards (values are computed client-side from the list)
const STAT_CARD_CONFIG = [
  { label: "Total Requests", key: "total", icon: Mail, delta: "", up: true },
  { label: "New", key: "new", icon: Inbox, delta: "", up: true },
  { label: "In Progress", key: "inProgress", icon: Clock, delta: "", up: true },
  { label: "Escalated", key: "escalated", icon: AlertTriangle, delta: "", up: false },
  { label: "Resolved", key: "resolved", icon: CheckCircle2, delta: "", up: false },
] as const;

interface Column {
  key: string;
  label: string;
  sortable?: boolean;
}

const COLUMNS: Column[] = [
  { key: "sender", label: "Sender", sortable: true },
  { key: "subject", label: "Subject", sortable: true },
  { key: "requestType", label: "Type", sortable: true },
  { key: "region", label: "Region", sortable: true },
  { key: "whitelisted", label: "Whitelisted", sortable: true },
  { key: "status", label: "Status", sortable: true },
  { key: "time", label: "Time", sortable: true },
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

// Colored pill rendering the email status with its human-readable label
function StatusPill({ status }: { status: string }) {
  const style = STATUS_STYLE[status.toLowerCase()] || { bg: "bg-[#F3F4F6]", text: "text-[#6B7280]", label: status };
  return (
    <span className={`text-[12px] font-medium px-2.5 py-1 rounded-full ${style.bg} ${style.text}`}>{style.label}</span>
  );
}

// Read-only detail modal for one email: metadata grid + subject + body, closes on
// backdrop click or Escape
function EmailDetailModal({ email, onClose }: { email: EmailRequestItem; onClose: () => void }) {
  const ss = STATUS_STYLE[email.status?.toLowerCase() || ""] || { bg: "bg-[#F3F4F6]", text: "text-[#6B7280]", label: email.status || "Unknown" };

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
            <Mail size={20} className="text-[#C60000]" />
            <span className="text-[16px] font-semibold" style={{ color: "var(--text)" }}>{email.email_id}</span>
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
              <p className="text-[11px] uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>Sender</p>
              <p className="text-[14px] font-medium" style={{ color: "var(--text)" }}>{email.requester_email || "Unknown"}</p>
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>Type</p>
              <p className="text-[14px] font-medium" style={{ color: "var(--text)" }}>{email.request_type || "—"}</p>
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>Region</p>
              <p className="text-[14px] font-medium" style={{ color: "var(--text)" }}>{email.region || "—"}</p>
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>POS Code</p>
              <p className="text-[14px] font-medium" style={{ color: "var(--text)" }}>{email.pos_code || "—"}</p>
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>Whitelisted</p>
              <p className="text-[14px] font-medium" style={{ color: "var(--text)" }}>{email.whitelisted === true || email.whitelisted === "yes" ? "Yes" : email.whitelisted === false || email.whitelisted === "no" ? "No" : email.whitelisted || "—"}</p>
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>Time</p>
              <p className="text-[14px] font-medium" style={{ color: "var(--text)" }}>{email.timestamp ? new Date(email.timestamp).toLocaleString() : "—"}</p>
            </div>
          </div>
          <div>
            <p className="text-[11px] uppercase tracking-wide mb-1" style={{ color: "var(--text-muted)" }}>Subject</p>
            <div className="rounded-lg p-3" style={{ backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }}>
              <p className="text-[13px] font-medium" style={{ color: "var(--text)" }}>{email.subject || "(No subject)"}</p>
            </div>
          </div>
          <div>
            <p className="text-[11px] uppercase tracking-wide mb-1" style={{ color: "var(--text-muted)" }}>Email Content</p>
            <div className="rounded-lg p-3" style={{ backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }}>
              <p className="text-[13px] whitespace-pre-wrap" style={{ color: "var(--text)" }}>{email.body || "No email content provided."}</p>
            </div>
          </div>
        </div>
        <div className="px-6 py-3.5 flex items-center justify-end" style={{ borderTop: "1px solid var(--border)" }}>
          <button
            onClick={onClose}
            className="px-4 py-1.5 text-xs font-semibold rounded-xl transition-colors cursor-pointer"
            style={{ backgroundColor: "var(--text)", color: "var(--card)" }}
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}

// Email requests page: full list from the API with client-side filtering, sorting,
// pagination (7 rows/page), stats cards, CSV export, and the detail modal
export function EmailRequestsPage() {
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [emails, setEmails] = useState<EmailRequestItem[]>([]);
  const [filters, setFilters] = useState({ search: "", requestType: "all", region: "all", whitelisted: "all", status: "all", dateRange: "all" });
  const [customDateFrom, setCustomDateFrom] = useState("");
  const [customDateTo, setCustomDateTo] = useState("");
  const today = new Date().toISOString().slice(0, 10);
  // Custom date-range validation: from <= to and neither date in the future
  const dateError = customDateFrom && customDateTo && customDateFrom > customDateTo
    ? "From date must be before To date"
    : (customDateFrom > today || customDateTo > today) ? "Date cannot be in the future" : null;
  const [page, setPage] = useState(1);
  const [sortConfig, setSortConfig] = useState<{ key: string; direction: "asc" | "desc" }>({ key: "time", direction: "desc" });
  const [selectedEmail, setSelectedEmail] = useState<EmailRequestItem | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { autoRefresh } = useAutoRefresh();

  // Fetch the full email list from the backend (filtering happens client-side)
  const fetchEmails = useCallback(async () => {
    try {
      setError(null);
      const data = await emailsApi.getAll();
      setEmails(data);
    } catch {
      setError("Failed to load emails. Please try again.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    fetchEmails();
  }, [fetchEmails]);

  // Poll every 15 seconds while auto-refresh is enabled (from AutoRefreshContext)
  useEffect(() => {
    if (!autoRefresh) return;
    const interval = setInterval(() => {
      fetchEmails();
    }, 15000);
    return () => clearInterval(interval);
  }, [autoRefresh, fetchEmails]);

  // Clicking a column header toggles asc/desc, or selects the new column (asc first)
  const handleSort = (key: string) => {
    setSortConfig((prev) => ({
      key,
      direction: prev.key === key && prev.direction === "asc" ? "desc" : "asc",
    }));
  };

  const requestTypes = ["VPN", "OTP Update", "Password Reset", "Unlock Account"];

  const regions = ["EST", "OUEST", "NORD", "SUD"];

  // Stat card values derived from the fetched list (new = received or new status)
  const stats = useMemo(() => {
    const total = emails.length;
    const newCount = emails.filter(e => e.status === 'received' || e.status === 'new').length;
    const inProgress = emails.filter(e => e.status === 'processing').length;
    const resolved = emails.filter(e => e.status === 'completed').length;
    const escalated = emails.filter(e => e.status === 'escalated').length;
    return { total, new: newCount, inProgress, resolved, escalated };
  }, [emails]);

  // Client-side filtering (search, type, region, whitelisted, status, date range)
  // followed by column sorting; date filters compare against the email timestamp
  const filtered = useMemo(() => {
    let result = emails.filter((e) => {
      const q = filters.search.toLowerCase();
      const matchesSearch = !q ||
        (e.requester_email && e.requester_email.toLowerCase().includes(q)) ||
        (e.subject && e.subject.toLowerCase().includes(q)) ||
        (e.email_id && e.email_id.toLowerCase().includes(q));
      const matchesType = filters.requestType === "all" || (filters.requestType === "none" ? !e.request_type : e.request_type === filters.requestType);
      const matchesRegion = filters.region === "all" || (e.region || "").toUpperCase() === filters.region.toUpperCase();
      const matchesWhitelisted = filters.whitelisted === "all" || (
        filters.whitelisted === "yes" ? (e.whitelisted === "yes" || e.whitelisted === true) :
        filters.whitelisted === "no" ? (e.whitelisted === "no" || e.whitelisted === false || e.whitelisted === null) : true
      );
      const matchesStatus = filters.status === "all" || (() => {
        const s = (e.status || "").toLowerCase();
        switch (filters.status) {
          case "new": return s === "received" || s === "new";
          case "processing": return s === "processing";
          case "awaiting_reply": return s === "awaiting_reply";
          case "escalated": return s === "escalated";
          case "completed": return s === "completed";
          case "failed": return s === "failed";
          default: return true;
        }
      })();
      const matchesDate = (filters.dateRange === "all" || dateError) ? true : (() => {
        if (!e.timestamp) return false;
        const d = new Date(e.timestamp);
        const now = new Date();
        switch (filters.dateRange) {
          case "today": return d.toDateString() === now.toDateString();
          case "7days": return (now.getTime() - d.getTime()) <= 7 * 86400000;
          case "30days": return (now.getTime() - d.getTime()) <= 30 * 86400000;
          case "custom": {
            if (!customDateFrom && !customDateTo) return true;
            const emailDate = d.toISOString().slice(0, 10);
            const from = customDateFrom || "0000-01-01";
            const to = customDateTo || "9999-12-31";
            return emailDate >= from && emailDate <= to;
          }
          default: return true;
        }
      })();
      return matchesSearch && matchesType && matchesRegion && matchesWhitelisted && matchesStatus && matchesDate;
    });

    result.sort((a, b) => {
      let comparison = 0;
      switch (sortConfig.key) {
        case "sender": comparison = String(a.requester_email ?? "").localeCompare(String(b.requester_email ?? "")); break;
        case "subject": comparison = String(a.subject ?? "").localeCompare(String(b.subject ?? "")); break;
        case "requestType": comparison = String(a.request_type ?? "").localeCompare(String(b.request_type ?? "")); break;
        case "region": comparison = String(a.region ?? "").localeCompare(String(b.region ?? "")); break;
        case "whitelisted": comparison = String(a.whitelisted ?? "").localeCompare(String(b.whitelisted ?? "")); break;
        case "status": comparison = String(a.status ?? "").localeCompare(String(b.status ?? "")); break;
        case "time": comparison = String(a.timestamp ?? "").localeCompare(String(b.timestamp ?? "")); break;
      }
      return sortConfig.direction === "asc" ? comparison : -comparison;
    });

    return result;
  }, [emails, filters, sortConfig, customDateFrom, customDateTo]);

  // Whether any filter is active (drives the "Clear all filters" button in the empty state)
  const anyFilterActive = filters.search || filters.requestType !== "all" || filters.region !== "all" || filters.whitelisted !== "all" || filters.status !== "all" || filters.dateRange !== "all";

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
                    {["Sender", "Subject", "Type", "Region", "Whitelisted", "Status", "Time", "Actions"].map((c) => (
                      <th key={c} className="px-5 py-3"><Skeleton className="h-3 w-16" /></th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {[...Array(7)].map((_, i) => (
                    <tr key={i} style={{ borderBottom: "1px solid var(--border)" }}>
                      {[...Array(8)].map((_, j) => (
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
                <Mail size={20} className="text-[#DC2626]" />
                <span style={{ color: "var(--text)" }}>{error}</span>
                <button onClick={fetchEmails} className="ml-auto px-4 py-2 rounded-lg text-sm font-medium cursor-pointer transition-colors" style={{ border: "1px solid var(--title)", color: "var(--title)" }}>Retry</button>
              </div>
            )}

            <div className="flex flex-wrap gap-4">
              {STAT_CARD_CONFIG.map((k) => {
                const Icon = k.icon;
                const value = stats[k.key as keyof typeof stats];
                return (
                  <div
                    key={k.label}
                    className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-4 flex items-center gap-4 flex-1 min-w-[180px]"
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
                    placeholder="Search by sender, subject, or ID..."
                    className="bg-transparent outline-none text-[13px] w-full"
                    style={{ color: "var(--text)" }}
                  />
                </div>
              </div>
              <div>
                <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>Type</label>
                <select
                  value={filters.requestType}
                  onChange={(e) => { setFilters({ ...filters, requestType: e.target.value }); setPage(1); }}
                  className="rounded-lg px-5 py-2.5 text-[14px] font-display outline-none transition-all duration-200 cursor-pointer"
                  style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
                >
                  <option value="all">All Types</option>
                  <option value="none">None</option>
                  {requestTypes.map(t => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>Region</label>
                <select
                  value={filters.region}
                  onChange={(e) => { setFilters({ ...filters, region: e.target.value }); setPage(1); }}
                  className="rounded-lg px-5 py-2.5 text-[14px] font-display outline-none transition-all duration-200 cursor-pointer"
                  style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
                >
                  <option value="all">All</option>
                  {regions.map(r => <option key={r} value={r}>{r}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>Whitelisted</label>
                <select
                  value={filters.whitelisted}
                  onChange={(e) => { setFilters({ ...filters, whitelisted: e.target.value }); setPage(1); }}
                  className="rounded-lg px-5 py-2.5 text-[14px] font-display outline-none transition-all duration-200 cursor-pointer"
                  style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
                >
                  <option value="all">All</option>
                  <option value="yes">Whitelisted</option>
                  <option value="no">Not Whitelisted</option>
                </select>
              </div>
              <div>
                <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>Status</label>
                <select
                  value={filters.status}
                  onChange={(e) => { setFilters({ ...filters, status: e.target.value }); setPage(1); }}
                  className="rounded-lg px-5 py-2.5 text-[14px] font-display outline-none transition-all duration-200 cursor-pointer"
                  style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
                >
                  <option value="all">All</option>
                  <option value="new">New</option>
                  <option value="processing">In Progress</option>
                  <option value="awaiting_reply">Awaiting Reply</option>
                  <option value="escalated">Escalated</option>
                  <option value="completed">Resolved</option>
                  <option value="failed">Failed</option>
                </select>
              </div>
              <div>
                <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>Date</label>
                <select
                  value={filters.dateRange}
                  onChange={(e) => { setFilters({ ...filters, dateRange: e.target.value }); setPage(1); }}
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
                      value={customDateFrom}
                      max={today}
                      onChange={(e) => { setCustomDateFrom(e.target.value); setPage(1); }}
                      className="rounded-lg px-5 py-2.5 text-[14px] font-display outline-none transition-all duration-200 cursor-pointer"
                      style={{ border: `1px solid ${dateError ? "#DC2626" : "var(--border)"}`, color: "var(--text)", backgroundColor: "var(--input-bg)" }}
                    />
                  </div>
                  <div>
                    <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>To</label>
                    <input
                      type="date"
                      value={customDateTo}
                      max={today}
                      onChange={(e) => { setCustomDateTo(e.target.value); setPage(1); }}
                      className="rounded-lg px-5 py-2.5 text-[14px] font-display outline-none transition-all duration-200 cursor-pointer"
                      style={{ border: `1px solid ${dateError ? "#DC2626" : "var(--border)"}`, color: "var(--text)", backgroundColor: "var(--input-bg)" }}
                    />
                  </div>
                  {dateError && (
                    <p className="text-[12px] font-display" style={{ color: "#DC2626" }}>{dateError}</p>
                  )}
                </>
              )}
              {/* CSV export of the currently filtered rows (UTF-8 BOM for Excel) */}
              <button
                onClick={() => {
                  const header = "Email ID,Sender,Subject,Type,Region,POS Code,Whitelisted,Status,Time\n";
const rows = filtered.map((e) => {
                      const w2 = e.whitelisted;
                      const wStr = w2 === true ? "yes" : w2 === false ? "no" : w2 || "";
                      return `"${e.email_id}","${e.requester_email || ""}","${(e.subject || "").replace(/"/g, '""')}","${e.request_type || ""}","${e.region || ""}","${e.pos_code || ""}","${wStr}","${e.status || ""}","${e.timestamp || ""}"`;
                    }).join("\n");
                  const blob = new Blob(["\uFEFF" + header + rows], { type: "text/csv;charset=utf-8" });
                  const url = URL.createObjectURL(blob);
                  const link = document.createElement("a");
                  link.href = url; link.download = "email_requests.csv"; link.click();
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
              {/* Reset all filters, clear custom dates, and re-fetch the list */}
              <button
                onClick={() => { setRefreshing(true); setFilters({ search: "", requestType: "all", region: "all", whitelisted: "all", status: "all", dateRange: "all" }); setCustomDateFrom(""); setCustomDateTo(""); setPage(1); fetchEmails(); }}
                disabled={refreshing}
                className="flex items-center gap-2 rounded-lg px-5 py-2.5 text-[14px] font-display font-medium transition-all duration-200 cursor-pointer"
                style={{ border: "1px solid var(--title)", color: "var(--title)" }}
                onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
                onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
              >
                <RefreshCw size={15} className={refreshing ? "animate-spin" : ""} />
                Clear Filters
              </button>
            </div>

            <div className="rounded-[13px] shadow overflow-x-auto" style={{ backgroundColor: "var(--card)" }}>
              {filtered.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-16 px-4">
                  <div className="size-12 rounded-full flex items-center justify-center mb-4" style={{ backgroundColor: "var(--icon-bg)" }}>
                    <SearchX size={22} style={{ color: "var(--text-muted)" }} />
                  </div>
                  <p className="text-[15px] font-display font-semibold" style={{ color: "var(--text)" }}>
                    {emails.length === 0 ? "No email requests found in database" : "No emails match your filters"}
                  </p>
                  <p className="text-[13px] mt-1" style={{ color: "var(--text-muted)" }}>
                    {emails.length === 0 ? "New incoming emails will appear here once processed" : "Try adjusting your search or filter criteria"}
                  </p>
                  {anyFilterActive && (
                    <button onClick={() => { setFilters({ search: "", requestType: "all", region: "all", whitelisted: "all", status: "all", dateRange: "all" }); setCustomDateFrom(""); setCustomDateTo(""); }} className="mt-4 px-4 py-2 rounded-lg text-[13px] font-display font-medium transition-colors cursor-pointer" style={{ border: "1px solid var(--border)", color: "var(--title)" }}
                      onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
                      onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}>Clear all filters</button>
                  )}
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
                    {/* Rows for the current page (7 per page); click opens the detail modal */}
                    {filtered.slice((page - 1) * 7, page * 7).map((email) => (
                      <tr
                        key={email.email_id}
                        className="transition-colors duration-150 cursor-pointer"
                        style={{ borderBottom: "1px solid var(--border)" }}
                        onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--input-bg)"; }}
                        onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
                        onClick={() => setSelectedEmail(email)}
                      >
                        <td className="px-5 py-4 text-[14px] font-display" style={{ color: "var(--text)" }}>{email.requester_email || "Unknown"}</td>
                        <td className="px-5 py-4 max-w-[200px]">
                          <p className="text-[13px] truncate" style={{ color: "var(--text-muted)" }} title={email.subject || ""}>{email.subject || "(No subject)"}</p>
                        </td>
                        <td className="px-5 py-4 text-[14px] font-display" style={{ color: "var(--text)" }}>{email.request_type || "—"}</td>
                        <td className="px-5 py-4 text-[14px] font-display" style={{ color: "var(--text)" }}>{email.region || "—"}</td>
                        <td className="px-5 py-4">
                          {/* Whitelisted accepts both boolean and string forms from the API */}
                          {(() => {
                            const w = email.whitelisted;
                            const isWhitelisted = w === "yes" || w === true;
                            const isNotWhitelisted = w === "no" || w === false;
                            return (
                              <span className="text-[13px]" style={{ color: isWhitelisted ? "#16A34A" : isNotWhitelisted ? "#DC2626" : "var(--text-muted)" }}>
                                {isWhitelisted ? "Yes" : isNotWhitelisted ? "No" : "—"}
                              </span>
                            );
                          })()}
                        </td>
                        <td className="px-5 py-4">
                          <StatusPill status={email.status || ''} />
                        </td>
                        <td className="px-5 py-4 text-[13px] font-display whitespace-nowrap" style={{ color: "var(--text)" }}>
                          {email.timestamp ? (
                            <div className="flex flex-col gap-0.5">
                              <span>{new Date(email.timestamp).toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit', year: '2-digit' })}</span>
                              <span className="text-[12px]" style={{ color: "var(--text-muted)" }}>{new Date(email.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false })}</span>
                            </div>
                          ) : "—"}
                        </td>
                        <td className="px-5 py-4">
                          <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
                            <button
                              onClick={() => setSelectedEmail(email)}
                              className="flex items-center gap-1.5 rounded-md px-3 py-1.5 text-[13px] font-display font-medium transition-all duration-200 cursor-pointer"
                              style={{ border: "1px solid var(--border)", color: "var(--title)" }}
                              onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
                              onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
                            >
                              <Eye size={13} />
                              View
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}

              <Pagination
                currentPage={page}
                totalPages={Math.ceil(filtered.length / 7)}
                onPageChange={setPage}
                showing={filtered.length}
                total={emails.length}
              />
            </div>
          </>
        )}
      </div>

      {selectedEmail && (
        <EmailDetailModal email={selectedEmail} onClose={() => setSelectedEmail(null)} />
      )}
    </div>
  );
}