import { useMemo, useState, useEffect, useRef } from 'react';
import { Calendar, Bell, ClipboardList, Settings, X, Menu, Database, Cpu, Zap, Activity, CheckCircle, AlertTriangle, XCircle, ChevronDown, ExternalLink, RefreshCw, Server, HardDrive, Network, Cpu as CpuIcon } from 'lucide-react';
import { generatePDF } from '../utils/generatePDF';
import { dashboardApi } from '../api/dashboard';
import type { SystemStatus, Notification } from '../types';

interface TopbarProps {
  title: string;
  subtitle: string;
  onToggleSidebar: () => void;
}

interface StatusDetail {
  id: string;
  label: string;
  icon: typeof Database;
  status: "healthy" | "degraded" | "down" | "active" | "inactive";
  items: { label: string; value: string }[];
}

// Small status pill (colored dot + label + icon) that opens a detail dropdown on click
function StatusDot({ 
  status, 
  label, 
  tooltip, 
  onClick,
  children
}: { 
  status: "healthy" | "degraded" | "down" | "active" | "inactive"; 
  label: string; 
  tooltip: string;
  onClick?: () => void;
  children?: React.ReactNode;
}) {
  const colors = {
    healthy: "bg-green-500",
    active: "bg-green-500",
    degraded: "bg-yellow-500",
    down: "bg-red-500",
    inactive: "bg-gray-400",
  };
  const icons = {
    healthy: CheckCircle,
    active: Activity,
    degraded: AlertTriangle,
    down: XCircle,
    inactive: XCircle,
  };
  const Icon = icons[status];
  
  return (
    <div 
      className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg cursor-pointer transition-all duration-200 hover:opacity-80 group"
      style={{ backgroundColor: "var(--input-bg)" }}
      title={tooltip}
      onClick={onClick}
    >
      <span className={`size-2 rounded-full ${colors[status]} animate-pulse`} />
      <span className="text-[11px] font-medium hidden sm:inline" style={{ color: "var(--text)" }}>{label}</span>
      <Icon size={12} className="text-[11px]" style={{ color: status === "healthy" || status === "active" ? "#16A34A" : status === "degraded" ? "#F59E0B" : "#DC2626" }} />
      {children}
    </div>
  );
}

// Dropdown panel listing the items/values of one system component (database, agent, API)
function StatusDetailDropdown({ detail, onClose }: { detail: StatusDetail | null; onClose: () => void }) {
  if (!detail) return null;

  const statusColors = {
    healthy: "#16A34A",
    active: "#16A34A",
    degraded: "#F59E0B",
    down: "#DC2626",
    inactive: "#6B7280",
  };

  const statusLabels = {
    healthy: "Healthy",
    active: "Active",
    degraded: "Degraded",
    down: "Down",
    inactive: "Inactive",
  };

  return (
    <>
      <div className="fixed inset-0 z-40" onClick={onClose} />
      <div className="absolute right-0 top-full mt-2 w-[300px] rounded-xl shadow-xl z-50 overflow-hidden" style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)" }}>
        <div className="flex items-center justify-between px-4 py-3" style={{ borderBottom: "1px solid var(--border)" }}>
          <div className="flex items-center gap-2">
            <detail.icon size={18} style={{ color: statusColors[detail.status] }} />
            <span className="text-[14px] font-semibold" style={{ color: "var(--text)" }}>{detail.label}</span>
          </div>
          <span 
            className="px-2 py-1 rounded-full text-[10px] font-medium"
            style={{ 
              backgroundColor: `${statusColors[detail.status]}20`,
              color: statusColors[detail.status]
            }}
          >
            {statusLabels[detail.status]}
          </span>
        </div>
        <div className="px-4 py-3 space-y-3 max-h-[400px] overflow-y-auto">
          {detail.items.map((item, i) => (
            <div key={i} className="flex justify-between gap-4 py-1 border-b border-b-dashed" style={{ borderColor: "var(--border)" }}>
              <span className="text-[12px]" style={{ color: "var(--text-muted)" }}>{item.label}</span>
              <span className="text-[12px] font-medium text-right" style={{ color: "var(--text)" }}>{item.value}</span>
            </div>
          ))}
        </div>
        <div className="px-4 py-2.5 text-center" style={{ borderTop: "1px solid var(--border)" }}>
          <button 
            onClick={onClose}
            className="text-[12px] font-medium cursor-pointer" 
            style={{ color: "var(--title)" }}
          >
            Close
          </button>
        </div>
      </div>
    </>
  );
}

// System status indicators (database / AI agent / backend API). Polls the status
// endpoint every 30s and falls back to a synthetic "all down" status on fetch failure
function SystemStatusIndicators() {
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [openDetail, setOpenDetail] = useState<StatusDetail | null>(null);

  const fetchStatus = async () => {
    try {
      const data = await dashboardApi.getSystemStatus();
      setStatus(data);
    } catch (error) {
      console.error("Failed to fetch system status:", error);
      setStatus({
        backend: "down",
        database: "disconnected",
        agent_active: false,
        ingestion_active: false,
        last_operation: null,
        timestamp: new Date().toISOString(),
      } as SystemStatus);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 30000);
    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return (
      <div className="flex items-center gap-1.5" style={{ backgroundColor: "var(--input-bg)" }}>
        <div className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg animate-pulse" style={{ backgroundColor: "var(--bg)" }}>
          <span className="size-2 rounded-full bg-gray-300" />
          <span className="text-[11px] font-medium" style={{ color: "var(--text-muted)" }}>Loading...</span>
        </div>
      </div>
    );
  }

  if (!status) return null;

  const dbStatus = status.database;
  const dbLatency = (status as any).database_latency_ms;
  const agentActive = status.agent_active;
  const lastOp = status.last_operation;
  const opsLastHour = (status as any).operations_last_hour;

  const dbTooltip = `Database: ${dbStatus}${dbLatency ? ` (${dbLatency}ms)` : ""}`;
  const agentTooltip = `AI Agent: ${agentActive ? "Active" : "Idle"} ${opsLastHour !== undefined ? `• ${opsLastHour} ops/hr` : ""}`;
  const lastOpTooltip = lastOp ? `Last operation: ${new Date(lastOp).toLocaleString()}` : "No recent operations";

  // Builds the detail payloads for the three status components (hardcoded metadata
  // like "PostgreSQL (Supabase)" / "FastAPI port 8080")
  const buildDetails = (): StatusDetail[] => [
    {
      id: "database",
      label: "Database",
      icon: Database,
      status: dbStatus === "connected" ? "healthy" : "degraded",
      items: [
        { label: "Status", value: dbStatus === "connected" ? "Connected" : "Degraded" },
        { label: "Latency", value: dbLatency ? `${dbLatency}ms` : "N/A" },
        { label: "Type", value: "PostgreSQL (Supabase)" },
        { label: "Pool", value: "Pooler (port 6543)" },
      ],
    },
    {
      id: "agent",
      label: "AI Agent",
      icon: CpuIcon,
      status: agentActive ? "active" : "inactive",
      items: [
        { label: "Status", value: agentActive ? "Processing emails" : "Idle" },
        { label: "Operations (last hour)", value: opsLastHour !== undefined ? String(opsLastHour) : "N/A" },
        { label: "Last operation", value: lastOp ? new Date(lastOp).toLocaleString() : "Never" },
        { label: "Model", value: "Gemini (via workflow)" },
        { label: "Workflow", value: "LangGraph" },
      ],
    },
    {
      id: "api",
      label: "Backend API",
      icon: Server,
      status: "healthy",
      items: [
        { label: "Status", value: "Healthy" },
        { label: "Framework", value: "FastAPI" },
        { label: "Port", value: "8080" },
        { label: "Uptime", value: lastOp ? `Since ${new Date(lastOp).toLocaleString()}` : "Unknown" },
        { label: "Docs", value: "/docs (Swagger)" },
      ],
    },
  ];

  return (
    <div className="hidden md:flex items-center gap-1.5 relative" style={{ backgroundColor: "var(--input-bg)" }}>
      {buildDetails().map((detail) => {
        const componentStatus = status;
        let dotStatus: "healthy" | "degraded" | "down" | "active" | "inactive";
        if (detail.id === "database") dotStatus = dbStatus === "connected" ? "healthy" : "degraded";
        else if (detail.id === "agent") dotStatus = agentActive ? "active" : "inactive";
        else dotStatus = "healthy";

        let tooltip = "";
        if (detail.id === "database") tooltip = dbTooltip;
        else if (detail.id === "agent") tooltip = agentTooltip;
        else tooltip = lastOpTooltip;

        return (
          <div key={detail.id} className="relative">
            <StatusDot
              status={dotStatus}
              label={detail.label}
              tooltip={tooltip}
              onClick={() => setOpenDetail(openDetail?.id === detail.id ? null : detail)}
            >
              <ChevronDown size={10} className="text-[10px] opacity-0 group-hover:opacity-100 transition-opacity" style={{ color: "var(--text-muted)" }} />
            </StatusDot>
            {openDetail?.id === detail.id && (
              <StatusDetailDropdown detail={openDetail} onClose={() => setOpenDetail(null)} />
            )}
          </div>
        );
      })}
    </div>
  );
}

// Sticky top bar: page title/subtitle, current date, system status indicators,
// notification bell with dropdown, PDF report download, and settings shortcut
export function Topbar({ title, subtitle, onToggleSidebar }: TopbarProps) {
  const [showNotifications, setShowNotifications] = useState(false);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [notifLoading, setNotifLoading] = useState(true);

  const today = useMemo(
    () => new Date().toLocaleDateString("en-US", { weekday: "long", year: "numeric", month: "long", day: "numeric" }),
    []
  );

  // Load read status from localStorage
  const getReadIds = (): Set<string> => {
    try {
      const stored = localStorage.getItem("notification_read_ids");
      return stored ? new Set(JSON.parse(stored)) : new Set();
    } catch {
      return new Set();
    }
  };

  const saveReadIds = (ids: Set<string>) => {
    try {
      localStorage.setItem("notification_read_ids", JSON.stringify(Array.from(ids)));
    } catch {}
  };

  // Fetch notifications from API and merge with localStorage read status
  // Fetch notifications and merge the server read-state with localStorage read-state
  // (local wins); poll every 60s and also listen for immediate refresh events
  const fetchNotifications = async () => {
    try {
      const data = await dashboardApi.getNotifications();
      const readIds = getReadIds();
      // Merge: API data + local read status (local wins for read status)
      const merged = data.map(n => ({
        ...n,
        read: n.read || readIds.has(n.id),
      }));
      setNotifications(merged);
    } catch (error) {
      console.error("Failed to fetch notifications:", error);
      setNotifications([]);
    } finally {
      setNotifLoading(false);
    }
  };

  // Notification wiring: 60s polling plus window events pushed by execute operations
  // ('notifications:refresh' triggers a refetch, 'notification:new' prepends live)
  useEffect(() => {
    fetchNotifications();
    // Poll every 60 seconds
    const interval = setInterval(fetchNotifications, 60000);
    
    // Listen for immediate refresh from operations
    const handleRefresh = () => fetchNotifications();
    window.addEventListener('notifications:refresh', handleRefresh);
    
    // Listen for new notification from operations - show immediately
    const handleNewNotification = (event: CustomEvent<Notification>) => {
      const newNotif = event.detail;
      setNotifications(prev => {
        // Avoid duplicates
        if (prev.some(n => n.id === newNotif.id)) return prev;
        return [newNotif, ...prev];
      });
    };
    window.addEventListener('notification:new', handleNewNotification as EventListener);
    
    return () => {
      clearInterval(interval);
      window.removeEventListener('notifications:refresh', handleRefresh);
      window.removeEventListener('notification:new', handleNewNotification as EventListener);
    };
  }, []);

  const unreadCount = notifications.filter(n => !n.read).length;

  // Mark all notifications as read when dropdown opens
  // Opening the dropdown marks every notification as read (localStorage + backend API)
  const handleNotificationClick = async () => {
    if (!showNotifications && unreadCount > 0) {
      const newReadIds = new Set(getReadIds());
      notifications.forEach(n => newReadIds.add(n.id));
      saveReadIds(newReadIds);
      
      setNotifications(prev => prev.map(n => ({ ...n, read: true })));
      // Also call API to mark as read on backend
      try {
        await dashboardApi.markNotificationsRead();
      } catch {
        // Silently fail
      }
    }
    setShowNotifications(!showNotifications);
  };

  // Format time for display
  // Relative time formatting: "Just now", "X min ago", "X hours ago", "X days ago"
  const formatTime = (isoTime: string) => {
    try {
      const date = new Date(isoTime);
      const now = new Date();
      const diffMs = now.getTime() - date.getTime();
      const diffMins = Math.floor(diffMs / 60000);
      const diffHours = Math.floor(diffMs / 3600000);
      const diffDays = Math.floor(diffMs / 86400000);

      if (diffMins < 1) return "Just now";
      if (diffMins < 60) return `${diffMins} min ago`;
      if (diffHours < 24) return `${diffHours} hour${diffHours > 1 ? 's' : ''} ago`;
      return `${diffDays} day${diffDays > 1 ? 's' : ''} ago`;
    } catch {
      return "Unknown";
    }
  };

  return (
    <>
      {/* Sticky header bar */}
      <div className="sticky top-0 z-30 h-[80px] flex items-center px-4 md:px-6 shadow-[0_4px_16px_0_rgba(0,0,0,0.06)]" style={{ backgroundColor: "var(--topbar-bg)" }}>
        {/* Left - Search */}
        <div className="flex-1 flex items-center gap-3 pl-0">
          <button
            onClick={onToggleSidebar}
            className="lg:hidden w-9 h-9 rounded-full flex items-center justify-center cursor-pointer transition-all duration-200 hover:opacity-80"
            style={{ backgroundColor: "var(--input-bg)" }}
          >
            <Menu size={16} style={{ color: "var(--text)" }} />
          </button>

        </div>

        {/* Middle - Date & System Status */}
        <div className="hidden md:flex items-center justify-center gap-4">
          <div className="flex items-center gap-2 rounded-lg px-4 py-2" style={{ backgroundColor: "var(--input-bg)" }}>
            <Calendar size={16} style={{ color: "var(--text-muted)" }} />
            <span className="text-[13px]" style={{ color: "var(--text-muted)" }}>{today}</span>
          </div>
          <SystemStatusIndicators />
        </div>

        {/* Right - Icons */}
        <div className="flex-1 flex items-center justify-end gap-2 sm:gap-3">
          <div className="relative">
            <button 
              onClick={handleNotificationClick}
              className="relative w-9 h-9 sm:w-10 sm:h-10 rounded-full flex items-center justify-center cursor-pointer transition-all duration-200 hover:opacity-80" 
              style={{ backgroundColor: "var(--input-bg)" }}
            >
              <Bell size={16} style={{ color: "var(--text)" }} />
              {unreadCount > 0 && (
                <span className="absolute -top-0.5 -right-0.5 bg-[#C60000] text-white text-[8px] sm:text-[9px] w-3.5 h-3.5 sm:w-4 sm:h-4 rounded-full flex items-center justify-center font-semibold animate-bounce">
                  {unreadCount}
                </span>
              )}
            </button>

            {/* Notification Dropdown */}
            {showNotifications && (
              <>
                <div className="fixed inset-0 z-40" onClick={() => setShowNotifications(false)} />
                <div className="absolute right-0 top-full mt-2 w-[320px] rounded-xl shadow-xl z-50 overflow-hidden" style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)" }}>
                  <div className="flex items-center justify-between px-4 py-3" style={{ borderBottom: "1px solid var(--border)" }}>
                    <p className="text-[14px] font-semibold" style={{ color: "var(--text)" }}>Notifications</p>
                    <button onClick={() => setShowNotifications(false)} className="cursor-pointer" style={{ color: "var(--text-muted)" }}>
                      <X size={16} />
                    </button>
                  </div>
                  <div className="max-h-[300px] overflow-y-auto">
                    {notifLoading ? (
                      <div className="px-4 py-6 text-center" style={{ color: "var(--text-muted)" }}>
                        <div className="flex justify-center">
                          <div className="animate-spin rounded-full h-6 w-6 border-2 border-[#C60000] border-t-transparent" />
                        </div>
                        <p className="text-[12px] mt-2">Loading notifications...</p>
                      </div>
                    ) : notifications.length === 0 ? (
                      <div className="px-4 py-6 text-center" style={{ color: "var(--text-muted)" }}>
                        <p className="text-[12px]">No notifications</p>
                      </div>
                    ) : (
                      notifications.map((notif) => (
                        <div 
                          key={notif.id} 
                          className="px-4 py-3 cursor-pointer transition-colors duration-150 hover:opacity-80"
                          style={{ 
                            backgroundColor: notif.read ? "var(--card)" : "var(--icon-bg)",
                            borderBottom: "1px solid var(--border)" 
                          }}
                        >
                          <div className="flex items-start gap-2">
                            {!notif.read && (
                              <span className="w-2 h-2 rounded-full bg-[#C60000] mt-1.5 shrink-0" />
                            )}
                            <div className="flex-1">
                              <p className="text-[12px] font-medium" style={{ color: "var(--text)" }}>{notif.title}</p>
                              <p className="text-[11px]" style={{ color: "var(--text-muted)" }}>{notif.message}</p>
                              <p className="text-[10px] mt-1" style={{ color: "var(--text-muted)" }}>{formatTime(notif.time)}</p>
                            </div>
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                  <div className="px-4 py-2.5 text-center" style={{ borderTop: "1px solid var(--border)" }}>
                      <button className="text-[12px] font-medium cursor-pointer" style={{ color: "var(--title)" }}>
                      View all notifications
                    </button>
                  </div>
                </div>
              </>
            )}
          </div>

          <button
            onClick={() => generatePDF()}
            className="w-9 h-9 sm:w-10 sm:h-10 rounded-full flex items-center justify-center cursor-pointer transition-all duration-200 hover:opacity-80"
            style={{ backgroundColor: "var(--input-bg)" }}
            title="Download PDF Report"
          >
            <ClipboardList size={16} style={{ color: "var(--text)" }} />
          </button>
          <button onClick={() => window.location.href = '/settings'} className="w-9 h-9 sm:w-10 sm:h-10 rounded-full flex items-center justify-center cursor-pointer transition-all duration-200 hover:opacity-80" style={{ backgroundColor: "var(--input-bg)" }}>
            <Settings size={16} style={{ color: "var(--text)" }} />
          </button>
        </div>
      </div>

      {/* Title - scrolls with content */}
      <div className="px-4 md:px-6 pt-6 pb-2">
        <h1 className="text-[26px] sm:text-[32px] md:text-[38px] font-bold" style={{ color: "var(--text)" }}>{title}</h1>
        <p className="text-[12px] sm:text-[13px]" style={{ color: "var(--text-muted)" }}>{subtitle}</p>
      </div>
    </>
  );
}