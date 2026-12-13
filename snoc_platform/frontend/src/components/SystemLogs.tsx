import { useState, useEffect, useRef, useMemo, Fragment } from 'react';
import {
  Terminal, Download, Trash2, Pause, Play,
  Search, AlertCircle, CheckCircle, Info, AlertTriangle,
} from 'lucide-react';

// Optional agent host from Vite env (empty string = same origin)
const AGENT_HOST = import.meta.env.VITE_AGENT_URL || '';

type LogSource = 'workflow' | 'ingestion' | 'all';
type LogLevel = 'info' | 'success' | 'warning' | 'error' | 'system';

interface ParsedLog {
  raw: string;
  level: LogLevel;
  timestamp: string;
  source: string;
  node: string;
  message: string;
}

// ── Parsing helpers ────────────────────────────────────────────────────

// Parses one raw log line into a structured row. Supports three formats:
// 1. "[system]" SSE control messages, 2. JSON workflow logs (containing "node"),
// 3. human-readable workflow lines "✓ [node] message — action",
// 4. ingestion lines "timestamp [LEVEL] module: message"; anything else falls back to info
function parseLogLine(line: string): ParsedLog {
  // System messages from the SSE stream
  if (line.startsWith('[system]')) {
    return { raw: line, level: 'system', timestamp: '', source: 'system', node: '', message: line.replace('[system] ', '') };
  }

  // JSON workflow log
  if (line.startsWith('{') && line.includes('"node"')) {
    try {
      const j = JSON.parse(line);
      const level: LogLevel = j.status === 'success' ? 'success' : j.status === 'failure' ? 'error' : 'info';
      return {
        raw: line,
        level,
        timestamp: j.timestamp || '',
        source: 'workflow',
        node: j.node || '',
        message: j.message || j.action || '',
      };
    } catch { /* fall through */ }
  }

  // Human-readable workflow log: ✓ [node] message — action
  const workflowMatch = line.match(/^([✓✗])\s*\[([^\]]+)\]\s*(.+?)\s*[—–-]\s*(.+)$/);
  if (workflowMatch) {
    return {
      raw: line,
      level: workflowMatch[1] === '✓' ? 'success' : 'error',
      timestamp: '',
      source: 'workflow',
      node: workflowMatch[2],
      message: `${workflowMatch[3]} — ${workflowMatch[4]}`,
    };
  }

  // Ingestion log: 2026-07-22T12:03:41 [INFO] module: message
  const ingestMatch = line.match(/^(\S+)\s+\[(\w+)\]\s+(\S+):\s+(.+)$/);
  if (ingestMatch) {
    const rawLevel = ingestMatch[2].toLowerCase();
    const level: LogLevel = rawLevel === 'error' ? 'error' : rawLevel === 'warning' ? 'warning' : 'info';
    return {
      raw: line,
      level,
      timestamp: ingestMatch[1],
      source: ingestMatch[3],
      node: '',
      message: ingestMatch[4],
    };
  }

  // Fallback
  return { raw: line, level: 'info', timestamp: '', source: '', node: '', message: line };
}

const LEVEL_ICONS: Record<LogLevel, typeof Info> = {
  info: Info,
  success: CheckCircle,
  warning: AlertTriangle,
  error: AlertCircle,
  system: Terminal,
};

const LEVEL_COLORS: Record<LogLevel, string> = {
  info: 'text-[var(--color-info)]',
  success: 'text-[var(--color-success)]',
  warning: 'text-[var(--color-warning)]',
  error: 'text-[var(--color-danger)]',
  system: '',
};

const LEVEL_BG: Record<LogLevel, string> = {
  info: '',
  success: '',
  warning: '',
  error: '',
  system: '',
};

// ── Component ──────────────────────────────────────────────────────────

// Real-time system log viewer: SSE stream from the agent host with source tabs,
// pause/clear/export, level and text filters, and expandable raw-log rows
export default function SystemLogsPage() {
  const [activeSource, setActiveSource] = useState<LogSource>('all');
  const [lines, setLines] = useState<ParsedLog[]>([]);
  const [paused, setPaused] = useState(false);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [levelFilter, setLevelFilter] = useState<LogLevel | 'all'>('all');
  const [expandedRow, setExpandedRow] = useState<number | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const eventSourceRef = useRef<EventSource | null>(null);

  // (Re)connect the SSE stream whenever the source tab changes
  useEffect(() => {
    connectSSE();
    return () => eventSourceRef.current?.close();
  }, [activeSource]);

  // Opens an EventSource on /logs/<source>/stream?tail=50. New chunks are parsed and
  // prepended (newest at top) with a hard cap of 1000 buffered lines; while paused,
  // incoming chunks are discarded
  const connectSSE = () => {
    eventSourceRef.current?.close();
    setError(null);
    setConnected(false);

    const url = `${AGENT_HOST}/logs/${activeSource}/stream?tail=50`;
    const es = new EventSource(url);
    eventSourceRef.current = es;

    es.onopen = () => { setConnected(true); setError(null); };
    es.onmessage = (event) => {
      if (paused) return;
      const newLines = event.data.split('\n').filter(Boolean);
      const parsed = newLines.map(parseLogLine);
      setLines(prev => {
        const updated = [...parsed, ...prev]; // newest at top
        return updated.slice(0, 1000);
      });
    };
    es.onerror = () => { setConnected(false); setError('Connection lost — reconnecting...'); };
  };

  // Auto-scroll to top (newest at top)
  useEffect(() => {
    if (!paused && scrollRef.current) {
      scrollRef.current.scrollTop = 0;
    }
  }, [lines, paused]);

  // Level + text filtering over the buffered lines (raw text, node, or message)
  const filtered = useMemo(() => {
    return lines.filter(l => {
      if (levelFilter !== 'all' && l.level !== levelFilter) return false;
      if (search) {
        const q = search.toLowerCase();
        return l.raw.toLowerCase().includes(q)
          || l.node.toLowerCase().includes(q)
          || l.message.toLowerCase().includes(q);
      }
      return true;
    });
  }, [lines, search, levelFilter]);

  const handlePause = () => setPaused(p => !p);
  const handleClear = () => setLines([]);

  // Export the filtered raw lines as a .txt file
  const handleExport = () => {
    const text = filtered.map(l => l.raw).join('\n');
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `snoc-system-logs-${new Date().toISOString().slice(0, 19)}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const tabs: { id: LogSource; label: string }[] = [
    { id: 'all', label: 'All' },
    { id: 'workflow', label: 'Workflow' },
    { id: 'ingestion', label: 'Ingestion' },
  ];

  const levelFilters: { id: LogLevel | 'all'; label: string }[] = [
    { id: 'all', label: 'All' },
    { id: 'error', label: 'Errors' },
    { id: 'success', label: 'Success' },
    { id: 'warning', label: 'Warnings' },
  ];

  return (
    <div className="space-y-4">
      {/* Row 1: Source tabs + connection + actions */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          {tabs.map(tab => (
            <button
              key={tab.id}
              onClick={() => setActiveSource(tab.id)}
              className="px-4 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer"
              style={{
                backgroundColor: activeSource === tab.id ? '#C60000' : 'var(--input-bg)',
                color: activeSource === tab.id ? '#fff' : 'var(--text-muted)',
              }}
              onMouseEnter={(e) => { if (activeSource !== tab.id) e.currentTarget.style.backgroundColor = 'var(--icon-bg)'; }}
              onMouseLeave={(e) => { if (activeSource !== tab.id) e.currentTarget.style.backgroundColor = 'var(--input-bg)'; }}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <span className={`flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full ${
            connected ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'
          }`}>
            <span className={`w-1.5 h-1.5 rounded-full ${connected ? 'bg-emerald-500' : 'bg-red-500'}`} />
            {connected ? 'Live' : 'Offline'}
          </span>

          <button onClick={handlePause}
            className="flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-xl transition-all shadow-sm cursor-pointer"
            style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)", color: "var(--text)" }}
            onMouseEnter={(e) => e.currentTarget.style.backgroundColor = "var(--icon-bg)"}
            onMouseLeave={(e) => e.currentTarget.style.backgroundColor = "var(--card)"}>
            {paused ? <Play size={14} /> : <Pause size={14} />}
            {paused ? 'Resume' : 'Pause'}
          </button>
          <button onClick={handleClear}
            className="flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-xl transition-all shadow-sm cursor-pointer"
            style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)", color: "var(--text)" }}
            onMouseEnter={(e) => e.currentTarget.style.backgroundColor = "var(--icon-bg)"}
            onMouseLeave={(e) => e.currentTarget.style.backgroundColor = "var(--card)"}>
            <Trash2 size={14} /> Clear
          </button>
          <button onClick={handleExport}
            className="flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-xl transition-all shadow-sm cursor-pointer"
            style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)", color: "var(--text)" }}
            onMouseEnter={(e) => e.currentTarget.style.backgroundColor = "var(--icon-bg)"}
            onMouseLeave={(e) => e.currentTarget.style.backgroundColor = "var(--card)"}>
            <Download size={14} /> Export
          </button>
        </div>
      </div>

      {/* Row 2: Search + level filters */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px] max-w-sm">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: "var(--text-muted)" }} />
          <input
            type="text"
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Filter by text, node, or message..."
            className="w-full pl-9 pr-3 py-2 text-xs rounded-lg outline-none focus:ring-2 focus:ring-[#C60000]/20 focus:border-[#C60000] transition-all"
            style={{ border: "1px solid var(--border)", backgroundColor: "var(--input-bg)", color: "var(--text)" }}
          />
        </div>

        <div className="flex items-center gap-1.5">
          {levelFilters.map(f => (
            <button
              key={f.id}
              onClick={() => setLevelFilter(f.id)}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer"
              style={{
                backgroundColor: levelFilter === f.id ? '#333' : 'var(--input-bg)',
                color: levelFilter === f.id ? '#fff' : 'var(--text-muted)',
              }}
              onMouseEnter={(e) => { if (levelFilter !== f.id) e.currentTarget.style.backgroundColor = 'var(--icon-bg)'; }}
              onMouseLeave={(e) => { if (levelFilter !== f.id) e.currentTarget.style.backgroundColor = 'var(--input-bg)'; }}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {/* Error banner */}
      {error && (
        <div className="flex items-center gap-2 bg-amber-50 border border-amber-200 text-amber-800 text-xs font-medium px-4 py-2 rounded-lg">
          <AlertTriangle size={14} className="animate-spin" />
          {error}
        </div>
      )}

      {/* Log table */}
      <div
        ref={scrollRef}
        className="rounded-2xl shadow-sm overflow-y-auto"
        style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)", height: 'calc(100vh - 320px)', minHeight: '400px' }}
      >
        {filtered.length === 0 ? (
          <div className="flex items-center justify-center h-full" style={{ color: "var(--text-muted)" }}>
            <div className="text-center space-y-2">
              <Terminal size={32} className="mx-auto opacity-40" />
              <p className="text-sm font-medium">
                {search || levelFilter !== 'all' ? 'No matching logs' : 'Waiting for logs...'}
              </p>
              <p className="text-xs opacity-60">
                {connected ? 'New entries will appear here in real time' : 'Connecting to log stream...'}
              </p>
            </div>
          </div>
        ) : (
          <table className="w-full text-left border-collapse">
            <thead className="sticky top-0 z-10">
              <tr className="text-[11px] font-bold uppercase tracking-wider" style={{ color: "var(--text-muted)", backgroundColor: "var(--input-bg)", borderBottom: "1px solid var(--border)" }}>
                <th className="py-3 px-4 w-8" />
                <th className="py-3 px-4 w-[160px]">Timestamp</th>
                <th className="py-3 px-4 w-[70px]">Level</th>
                <th className="py-3 px-4 w-[120px]">Source</th>
                <th className="py-3 px-4 w-[120px]">Node</th>
                <th className="py-3 px-4">Message</th>
              </tr>
            </thead>
            <tbody className="text-[13px]" style={{ color: "var(--text)" }}>
              {filtered.map((log, i) => {
                const Icon = LEVEL_ICONS[log.level];
                const isExpanded = expandedRow === i;
                return (
                  <Fragment key={i}>
                    <tr
                      onClick={() => setExpandedRow(isExpanded ? null : i)}
                      className={`transition-colors cursor-pointer ${LEVEL_BG[log.level]}`}
                      style={{ borderBottom: "1px solid var(--border)" }}
                      onMouseEnter={(e) => { if (!LEVEL_BG[log.level]) e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
                      onMouseLeave={(e) => { if (!LEVEL_BG[log.level]) e.currentTarget.style.backgroundColor = ""; }}
                    >
                      <td className="py-2.5 px-4">
                        <Icon size={14} className={LEVEL_COLORS[log.level]} />
                      </td>
                      <td className="py-2.5 px-4 font-mono whitespace-nowrap text-[12px]" style={{ color: "var(--text-muted)" }}>
                        {log.timestamp || <span style={{ color: "var(--border)" }}>——</span>}
                      </td>
                      <td className="py-2.5 px-4">
                        <span className={`inline-block px-2 py-0.5 rounded text-[11px] font-semibold uppercase ${LEVEL_COLORS[log.level]}`}>
                          {log.level}
                        </span>
                      </td>
                      <td className="py-2.5 px-4 whitespace-nowrap overflow-hidden text-ellipsis max-w-[120px]" title={log.source} style={{ color: "var(--text)" }}>
                        {log.source}
                      </td>
                      <td className="py-2.5 px-4 whitespace-nowrap overflow-hidden text-ellipsis max-w-[120px]" title={log.node} style={{ color: "var(--text)" }}>
                        {log.node}
                      </td>
                      <td className="py-2.5 px-4 whitespace-pre-wrap break-all" style={{ color: "var(--text)" }}>
                        {log.message}
                      </td>
                    </tr>
                    {isExpanded && (
                      <tr style={{ backgroundColor: "var(--input-bg)" }}>
                        <td colSpan={6} className="px-8 py-4">
                          <div className="text-[11px]">
                            <span className="font-semibold uppercase tracking-wider" style={{ color: "var(--text-muted)" }}>Raw Log</span>
                            <pre className="mt-1.5 rounded-lg p-3 font-mono text-[11px] whitespace-pre-wrap overflow-x-auto max-h-64 overflow-y-auto"
                              style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)", color: "var(--text)" }}>
                              {(() => {
                                try {
                                  return JSON.stringify(JSON.parse(log.raw), null, 2);
                                } catch {
                                  return log.raw;
                                }
                              })()}
                            </pre>
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* Footer */}
      <div className="flex items-center justify-between text-xs rounded-xl px-4 py-2.5"
        style={{ color: "var(--text-muted)", backgroundColor: "var(--input-bg)" }}>
        <span>
          Showing <strong>{filtered.length}</strong> of <strong>{lines.length}</strong> lines
          {paused && filtered.length > 0 && <span className="text-amber-500 ml-2">(paused)</span>}
        </span>
        <span style={{ color: "var(--text-muted)" }}>Newest at top</span>
      </div>
    </div>
  );
}
