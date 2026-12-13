// Main dashboard page (the one actually routed in App.tsx). Fetches the
// aggregated DashboardData, renders KPI/chart/insight cards, and provides
// quick-action buttons that navigate to the Execute Operations page with a
// pre-selected tab. Shows skeleton placeholders while loading.
import { useState, useEffect } from 'react';
import { Lock, KeyRound, Smartphone, Globe, ArrowRight } from 'lucide-react';
import { KpiCards } from './KpiCards';
import { WorkflowHealthCard } from './WorkflowHealthCard';
import { WorkflowTimelineCard } from './WorkflowTimelineCard';
import { OperationsByTypeCard } from './OperationsByTypeCard';
import { InsightsCard } from './InsightsCard';
import { RecentActivityCard } from './RecentActivityCard';
import { KpiCardSkeleton, ChartSkeleton, TimelineSkeleton, BarChartSkeleton, InsightsSkeleton, TableSkeleton } from './Skeleton';
import { dashboardApi } from '../api/dashboard';
import type { DashboardData } from '../types';

// Quick actions: each button jumps to the execute page with its tab open.
const QUICK_ACTIONS = [
  { label: "Unlock Account", tab: "unlock", icon: Lock, color: "#DC2626", desc: "Unlock a locked POS account" },
  { label: "Reset Password", tab: "password", icon: KeyRound, color: "#F59E0B", desc: "Reset account password" },
  { label: "Update OTP", tab: "otp", icon: Smartphone, color: "#2563EB", desc: "Change OTP number" },
  { label: "Create VPN", tab: "vpn", icon: Globe, color: "#16A34A", desc: "Provision new VPN access" },
];

export function DashboardPage({ onNavigate }: { onNavigate?: (id: string, params?: { tab?: string; posCode?: string }) => void }) {
  const [loading, setLoading] = useState(true);
  const [data, setData] = useState<DashboardData | null>(null);

  // Fetch the full dashboard payload once; on failure fall back to an empty
  // data shape so the cards still render with zeroed values.
  useEffect(() => {
    dashboardApi.getFull()
      .then(setData)
      .catch(() => {
        setData({
          kpis: { emails_today: 0, ai_success_rate: 0, operations_today: 0, pending_escalations: 0 },
          workflow_health: [],
          workflow_timeline: [],
          email_trend: [],
          operations_by_type: [],
          recent_activity: [],
          insights: [],
        });
      })
      .finally(() => setLoading(false));
  }, []);

  // While loading (or without data) render matching skeletons per section.
  if (loading || !data) {
    return (
      <div className="flex flex-col gap-8">
        <div>
          <p className="font-semibold text-[15px] mb-3" style={{ color: "var(--title)" }}>KPI Cards</p>
          <div className="flex flex-wrap gap-4">
            {[...Array(4)].map((_, i) => <KpiCardSkeleton key={i} />)}
          </div>
        </div>
        <div className="flex flex-wrap gap-5">
          <ChartSkeleton />
          <TimelineSkeleton />
          <BarChartSkeleton />
        </div>
        <div className="flex flex-wrap gap-5">
          <InsightsSkeleton />
          <TableSkeleton />
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-8">
      <KpiCards data={data.kpis} />
      <div className="flex flex-wrap gap-5">
        <WorkflowHealthCard data={data.workflow_health} />
        <WorkflowTimelineCard data={data.email_trend} />
        <OperationsByTypeCard data={data.operations_by_type} />
      </div>
      <div className="flex flex-wrap gap-5">
        <InsightsCard data={data.insights} />
        <RecentActivityCard data={data.recent_activity} />
      </div>

      {/* Quick action buttons: navigate to the execute page with the tab. */}
      <div>
        <p className="font-semibold text-[15px] mb-3" style={{ color: "var(--title)" }}>Quick Actions</p>
        <div className="flex flex-wrap gap-4">
          {QUICK_ACTIONS.map((action) => {
            const Icon = action.icon;
            return (
              <button
                key={action.tab}
                onClick={() => onNavigate?.("execute", { tab: action.tab })}
                className="flex-1 min-w-[200px] rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-4 flex items-center gap-4 transition-all duration-200 hover:shadow-[0_8px_20px_-4px_rgba(0,0,0,0.15)] hover:scale-[1.02] cursor-pointer text-left"
                style={{ backgroundColor: "var(--card)" }}
              >
                <div className="size-[46px] rounded-xl flex items-center justify-center shrink-0" style={{ backgroundColor: `${action.color}15` }}>
                  <Icon size={22} color={action.color} />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-[14px] font-semibold" style={{ color: "var(--text)" }}>{action.label}</p>
                  <p className="text-[12px] mt-0.5" style={{ color: "var(--text-muted)" }}>{action.desc}</p>
                </div>
                <ArrowRight size={18} style={{ color: "var(--text-muted)" }} />
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
