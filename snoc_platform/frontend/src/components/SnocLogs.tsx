import { useState, useEffect, useMemo } from 'react';
import {
  Bot, User, Cpu, Download, ExternalLink, Search
} from 'lucide-react';
import { snocLogsApi } from '../api/snocLogs';
import { Pagination } from './Pagination';
import type { SnocLogEntry } from '../types';

// Rows per page for the logs table
const PER_PAGE = 15;

const today = new Date().toISOString().slice(0, 10);

// SNOC logs page: "agent vs human vs errors" tabs, search, date-range filter,
// client-side pagination, and CSV export of the filtered rows
export default function SnocLogsPage() {
  const [logs, setLogs] = useState<SnocLogEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'all' | 'ai' | 'human' | 'failed'>('all');
  const [search, setSearch] = useState('');
  const [dateRange, setDateRange] = useState<'all' | 'today' | '7days' | '30days' | 'custom'>('all');
  const [customFrom, setCustomFrom] = useState('');
  const [customTo, setCustomTo] = useState('');
  const [page, setPage] = useState(1);

  // Load the full log list once on mount (all filtering is client-side)
  useEffect(() => {
    snocLogsApi.getAll()
      .then(setLogs)
      .catch(() => setLogs([]))
      .finally(() => setLoading(false));
  }, []);

  // Apply the tab (actor type / failed result), search, and date-range filters.
  // Custom ranges include the whole "to" day by setting its end to 23:59:59.999
  const filteredLogs = useMemo(() => {
    let result = logs.filter((log) => {
      if (activeTab === 'ai') return log.actor_type === 'ai';
      if (activeTab === 'human') return log.actor_type === 'human';
      if (activeTab === 'failed') return log.result === 'Failed';
      return true;
    });

    if (search.trim()) {
      const q = search.toLowerCase();
      result = result.filter((log) =>
        (log.actor || '').toLowerCase().includes(q) ||
        (log.action || '').toLowerCase().includes(q) ||
        (log.target || '').toLowerCase().includes(q)
      );
    }

    if (dateRange !== 'all') {
      const now = new Date();
      let from: Date | null = null;
      let to: Date | null = null;

      if (dateRange === 'today') {
        from = new Date(now.getFullYear(), now.getMonth(), now.getDate());
      } else if (dateRange === '7days') {
        from = new Date(now.getTime() - 7 * 86400000);
      } else if (dateRange === '30days') {
        from = new Date(now.getTime() - 30 * 86400000);
      } else if (dateRange === 'custom') {
        if (customFrom) from = new Date(customFrom);
        if (customTo) {
          to = new Date(customTo);
          to.setHours(23, 59, 59, 999);
        }
      }

      if (from || to) {
        result = result.filter((log) => {
          const d = new Date(log.timestamp);
          if (from && d < from) return false;
          if (to && d > to) return false;
          return true;
        });
      }
    }

    return result;
  }, [logs, activeTab, search, dateRange, customFrom, customTo]);

  const totalPages = Math.ceil(filteredLogs.length / PER_PAGE);
  const pagedLogs = filteredLogs.slice((page - 1) * PER_PAGE, page * PER_PAGE);

  // CSV export of the filtered logs (values wrapped in quotes)
  const handleExport = () => {
    const headers = ['Timestamp', 'Actor', 'Action', 'Target', 'Result'];
    const rows = filteredLogs.map((log) =>
      [log.timestamp, log.actor, log.action, log.target, log.result].map((v) => `"${v}"`).join(',')
    );
    const csv = [headers.join(','), ...rows].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `snoc-logs-${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4">
      {/* Filter Bar */}
      <div className="flex flex-wrap items-end gap-4 rounded-[13px] shadow p-4" style={{ backgroundColor: "var(--card)" }}>
        {/* Search */}
        <div className="flex-1 min-w-[220px]">
          <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>Search</label>
          <div className="flex items-center gap-2 rounded-lg px-4 py-2.5 w-full" style={{ backgroundColor: "var(--input-bg)" }}>
            <Search size={14} style={{ color: "var(--text-muted)" }} />
            <input
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              placeholder="Search actor, action, or target..."
              className="bg-transparent outline-none text-[13px] w-full"
              style={{ color: "var(--text)" }}
            />
          </div>
        </div>

        {/* Date Range */}
        <div>
          <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>Date Range</label>
          <select
            value={dateRange}
            onChange={(e) => { setDateRange(e.target.value as any); setPage(1); }}
            className="rounded-lg px-4 py-2.5 text-[13px] font-display outline-none transition-all duration-200 cursor-pointer"
            style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
          >
            <option value="all">All Time</option>
            <option value="today">Today</option>
            <option value="7days">Last 7 Days</option>
            <option value="30days">Last 30 Days</option>
            <option value="custom">Custom Range</option>
          </select>
        </div>

        {dateRange === 'custom' && (
          <>
            <div>
              <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>From</label>
              <input
                type="date"
                value={customFrom}
                onChange={(e) => { setCustomFrom(e.target.value); setPage(1); }}
                max={today}
                className="rounded-lg px-4 py-2.5 text-[13px] font-display outline-none transition-all duration-200 cursor-pointer"
                style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
              />
            </div>
            <div>
              <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>To</label>
              <input
                type="date"
                value={customTo}
                onChange={(e) => { setCustomTo(e.target.value); setPage(1); }}
                min={customFrom || undefined}
                max={today}
                className="rounded-lg px-4 py-2.5 text-[13px] font-display outline-none transition-all duration-200 cursor-pointer"
                style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
              />
            </div>
          </>
        )}

        {/* Export */}
        <button
          onClick={handleExport}
          className="flex items-center gap-2 rounded-lg px-5 py-2.5 text-[13px] font-display font-medium transition-all duration-200 cursor-pointer"
          style={{ border: "1px solid var(--title)", color: "var(--title)" }}
          onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
          onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
        >
          <Download size={14} /> Export
        </button>
      </div>

      {/* Filter Tabs */}
      <div className="flex items-center gap-2">
        {[
          { id: 'all', label: 'All Actions' },
          { id: 'ai', label: 'Agent Only' },
          { id: 'human', label: 'Human Only' },
          { id: 'failed', label: 'Errors Only' },
        ].map((tab) => {
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => { setActiveTab(tab.id as any); setPage(1); }}
              className={`px-4 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer`}
              style={{
                backgroundColor: isActive ? "#C60000" : "var(--input-bg)",
                color: isActive ? "#fff" : "var(--text-muted)",
              }}
            >
              {tab.label}
            </button>
          );
        })}
        {(search || dateRange !== 'all' || activeTab !== 'all') && (
          <button
            onClick={() => { setSearch(''); setDateRange('all'); setActiveTab('all'); setCustomFrom(''); setCustomTo(''); setPage(1); }}
            className="px-4 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer"
            style={{ border: "1px solid var(--border)", color: "var(--title)" }}
            onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
            onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
          >
            Clear Filters
          </button>
        )}
      </div>

      {/* Logs Table Card */}
      <div className="rounded-2xl shadow-sm overflow-hidden flex flex-col" style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)" }}>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="text-[11px] font-bold uppercase tracking-wider" style={{ borderBottom: "1px solid var(--border)", color: "var(--title)" }}>
                <th className="py-4 px-6 font-bold">Timestamp</th>
                <th className="py-4 px-6 font-bold">Actor</th>
                <th className="py-4 px-6 font-bold">Action</th>
                <th className="py-4 px-6 font-bold">Target</th>
                <th className="py-4 px-6 font-bold">Result</th>
              </tr>
            </thead>
            <tbody className="text-xs">
              {pagedLogs.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-12 text-center text-sm font-medium" style={{ color: "var(--text-muted)" }}>
                    {loading ? "Loading logs..." : "No logs found"}
                  </td>
                </tr>
              ) : (pagedLogs.map((log, idx) => (
                <tr key={log.id} className="transition-colors" style={{ borderTop: idx > 0 ? "1px solid var(--border)" : undefined }}
                    onMouseEnter={(e) => e.currentTarget.style.backgroundColor = "var(--input-bg)"}
                    onMouseLeave={(e) => e.currentTarget.style.backgroundColor = "transparent"}>
                  <td className="py-4 px-6 font-mono whitespace-nowrap" style={{ color: "var(--text-muted)" }}>
                    {new Date(log.timestamp).toLocaleDateString("en-GB", { day: "2-digit", month: "2-digit", year: "numeric" })}{" "}
                    {new Date(log.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false })}
                  </td>
                  <td className="py-4 px-6 whitespace-nowrap">
                    <div className="flex items-center gap-2">
                      <span className="p-1 rounded-md" style={{
                        backgroundColor: "var(--input-bg)",
                        color: log.actor_type === 'ai' ? "var(--color-danger)" :
                               log.actor_type === 'human' ? "var(--color-info)" :
                               "var(--text-muted)",
                      }}>
                        {log.actor_type === 'ai' && <Bot size={13} />}
                        {log.actor_type === 'human' && <User size={13} />}
                        {log.actor_type === 'system' && <Cpu size={13} />}
                      </span>
                      <span className="font-semibold" style={{ color: "var(--text)" }}>{log.actor || "System"}</span>
                    </div>
                  </td>
                  <td className="py-4 px-6 font-medium whitespace-nowrap" style={{ color: "var(--text)" }}>
                    {log.action}
                  </td>
                  <td className="py-4 px-6 whitespace-nowrap">
                    <span className="font-mono px-2 py-1 rounded-md text-[11px] inline-flex items-center gap-1 group cursor-pointer" style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }}>
                      {log.target || "-"}
                      <ExternalLink size={10} className="opacity-0 group-hover:opacity-100 transition-opacity" style={{ color: "var(--text-muted)" }} />
                    </span>
                  </td>
                  <td className="py-4 px-6 whitespace-nowrap">
                    <span className="inline-block px-3 py-0.5 rounded-full text-[11px] font-semibold" style={{
                      backgroundColor: log.result === 'Success' ? "var(--badge-unlocked-bg)" :
                                        log.result === 'Failed' ? "var(--badge-locked-bg)" :
                                        "var(--badge-pending-bg)",
                      color: log.result === 'Success' ? "var(--badge-unlocked-text)" :
                             log.result === 'Failed' ? "var(--badge-locked-text)" :
                             "var(--badge-pending-text)",
                      border: log.result === 'Success' ? "1px solid var(--badge-unlocked-dot)" :
                              log.result === 'Failed' ? "1px solid var(--badge-locked-dot)" :
                              "1px solid var(--badge-pending-dot)",
                    }}>
                      {log.result}
                    </span>
                  </td>
                </tr>
              )))}
            </tbody>
          </table>
        </div>

        <Pagination
          currentPage={page}
          totalPages={totalPages}
          onPageChange={setPage}
          showing={pagedLogs.length}
          total={filteredLogs.length}
          perPage={PER_PAGE}
        />
      </div>
    </div>
  );
}
