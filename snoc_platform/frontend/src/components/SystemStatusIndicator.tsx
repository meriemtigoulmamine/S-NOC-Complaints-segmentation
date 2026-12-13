// Top-bar system status dots: polls /api/dashboard/system-status (or the
// dashboard API equivalent) and shows one colored icon per component
// (database, backend, AI agent, email ingestion), with a tooltip on hover.
import { useEffect, useState } from 'react';
import { Database, Cpu, Server, Globe, AlertTriangle, CheckCircle, XCircle, Loader2 } from 'lucide-react';
import { dashboardApi } from '../api/dashboard';
import type { SystemStatusComponent } from '../types';

interface SystemStatusIndicatorProps {
  autoRefresh?: boolean;
  refreshInterval?: number;
}

// Labels/icons for the four monitored components (polled in order).
const STATUS_CONFIG: Record<string, { label: string; icon: typeof Database }> = {
  database: { label: "Database", icon: Database },
  backend: { label: "Backend API", icon: Server },
  agent: { label: "AI Agent", icon: Cpu },
  ingestion: { label: "Email Ingestion", icon: Globe },
};

// Map a component status to a color: green healthy/active, amber degraded,
// red down/inactive, gray unknown.
function getStatusColor(status: SystemStatusComponent["status"]): string {
  switch (status) {
    case "healthy":
    case "active":
      return "#16A34A";
    case "degraded":
      return "#F59E0B";
    case "down":
    case "inactive":
      return "#DC2626";
    default:
      return "#6B7280";
  }
}

// Pick the icon matching a component status (check/alert/error).
function getStatusIcon(status: SystemStatusComponent["status"]): typeof CheckCircle {
  if (status === "healthy" || status === "active") return CheckCircle;
  if (status === "degraded") return AlertTriangle;
  return XCircle;
}

export function SystemStatusIndicator({ autoRefresh = true, refreshInterval = 30000 }: SystemStatusIndicatorProps) {
  // Start with all components "down / checking..." until the first poll.
  const [components, setComponents] = useState<SystemStatusComponent[]>([
    { id: "database", label: "Database", status: "down", tooltip: "Checking..." },
    { id: "backend", label: "Backend API", status: "down", tooltip: "Checking..." },
    { id: "agent", label: "AI Agent", status: "down", tooltip: "Checking..." },
    { id: "ingestion", label: "Email Ingestion", status: "down", tooltip: "Checking..." },
  ]);
  const [loading, setLoading] = useState(true);
  const [lastUpdate, setLastUpdate] = useState<Date | null>(null);

  // Fetch the status payload and translate it into per-component entries
  // with tooltip text; on failure mark everything as down.
  const fetchStatus = async () => {
    try {
      const data = await dashboardApi.getSystemStatus();
      const now = new Date();
      
      setComponents([
        {
          id: "database",
          label: "Database",
          status: data.database === "connected" ? "healthy" : "down",
          tooltip: `Latency: ${data.database_latency_ms || "N/A"}ms\nLast check: ${now.toLocaleTimeString()}`,
        },
        {
          id: "backend",
          label: "Backend API",
          status: data.api?.status === "healthy" ? "healthy" : "down",
          tooltip: `Status: ${data.api?.status || "unknown"}\nLast check: ${now.toLocaleTimeString()}`,
        },
        {
          id: "agent",
          label: "AI Agent",
          status: data.agent_active ? "active" : "inactive",
          tooltip: data.last_operation 
            ? `Last operation: ${new Date(data.last_operation).toLocaleTimeString()}\nOps last hour: ${data.operations_last_hour || 0}`
            : "No recent activity",
        },
        {
          id: "ingestion",
          label: "Email Ingestion",
          status: data.ingestion_active ? "active" : "inactive",
          tooltip: data.ingestion_last_poll
            ? `Last poll: ${new Date(data.ingestion_last_poll).toLocaleTimeString()}`
            : "Status unknown",
        },
      ]);
      setLastUpdate(now);
    } catch (error) {
      console.error("Failed to fetch system status:", error);
      setComponents(prev => prev.map(c => ({ ...c, status: "down", tooltip: "Failed to fetch status" })));
    } finally {
      setLoading(false);
    }
  };

  // Poll once on mount, then every refreshInterval while autoRefresh is on.
  useEffect(() => {
    fetchStatus();
    if (autoRefresh) {
      const interval = setInterval(fetchStatus, refreshInterval);
      return () => clearInterval(interval);
    }
  }, [autoRefresh, refreshInterval]);

  // Initial load: show static gray pulsing dots instead of icons.
  if (loading) {
    return (
      <div className="flex items-center gap-1.5" title="Loading system status...">
        {Object.keys(STATUS_CONFIG).map(key => (
          <span key={key} className="w-2.5 h-2.5 rounded-full bg-gray-300 animate-pulse" />
        ))}
      </div>
    );
  }

  return (
    <div className="flex items-center gap-1.5">
      {components.map((comp) => {
        const Icon = getStatusIcon(comp.status);
        const color = getStatusColor(comp.status);
        return (
          <div
            key={comp.id}
            className="relative group"
            title={comp.tooltip}
          >
            <div 
              className="flex items-center justify-center w-7 h-7 rounded-full cursor-help transition-colors"
              style={{ backgroundColor: `${color}15` }}
            >
              <Icon size={12} style={{ color }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}