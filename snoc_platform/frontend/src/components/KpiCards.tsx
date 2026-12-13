// KPI cards row: renders one card per KPI definition with today's value,
// yesterday/last-month comparisons (absolute diff or percentage depending on
// the metric), and a detail modal opened on click.
import { useState } from 'react';
import { Users, Cpu, Grid3x3, ShieldAlert, X, TrendingUp, TrendingDown, Minus } from 'lucide-react';
import type { KpiData } from '../types';

interface KpiCardsProps {
  data: KpiData;
}

// Declarative config of the four KPI cards: which key to read, optional
// comparison keys (absolute = show raw diff, isRate = show percentage).
const KPI_DEFS = [
  { id: "emails", label: "Emails Today", key: "emails_today" as const, icon: Users, compareKey: "emails_yesterday", compareLabel: "vs yesterday", monthlyKey: "emails_last_month", monthlyLabel: "vs last month", absolute: true },
  { id: "operations", label: "Operations Today", key: "operations_today" as const, icon: Grid3x3, compareKey: "operations_yesterday", compareLabel: "vs yesterday", monthlyKey: "operations_last_month", monthlyLabel: "vs last month", absolute: true },
  { id: "escalations", label: "Pending Escalations", key: "pending_escalations" as const, icon: ShieldAlert, accent: "#F59E0B" },
  { id: "success", label: "AI Success Rate", key: "ai_success_rate" as const, suffix: "%", icon: Cpu, compareKey: "success_rate_yesterday", compareLabel: "vs yesterday", monthlyKey: "success_rate_last_month", monthlyLabel: "vs last month", isRate: true },
];

// Modal shown after clicking a KPI card: large value with its label.
interface DetailModalProps {
  label: string;
  value: string;
  icon: typeof Users;
  onClose: () => void;
}

function DetailModal({ label, value, icon: Icon, onClose }: DetailModalProps) {
  return (
    // Fixed overlay with a dimmed backdrop (click = close).
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />
      <div className="relative rounded-2xl shadow-xl p-6 w-full max-w-md" style={{ backgroundColor: "var(--card)" }}>
        <button
          onClick={onClose}
          className="absolute top-4 right-4 w-8 h-8 rounded-full flex items-center justify-center cursor-pointer transition-colors duration-200"
          style={{ color: "var(--text-muted)" }}
        >
          <X size={18} />
        </button>

        <div className="flex items-center gap-4 mb-6">
          <div className="w-14 h-14 rounded-full flex items-center justify-center" style={{ backgroundColor: "var(--icon-bg)" }}>
            <Icon size={28} color="#56483B" strokeWidth={1.8} />
          </div>
          <div>
            <p className="text-[14px]" style={{ color: "var(--text-muted)" }}>{label}</p>
            <p className="text-[36px] font-bold leading-none" style={{ color: "var(--text)" }}>{value}</p>
          </div>
        </div>
      </div>
    </div>
  );
}

// Renders the "vs yesterday" / "vs last month" comparison line.
// - previous===0 && current===0  -> "no data"
// - previous===0 for a rate      -> "+∞%" (growth from zero)
// - absolute metrics             -> raw signed diff
// - otherwise                    -> signed percentage change
function ComparisonText({ current, previous, label, isRate = false, absolute = false }: { current: number; previous: number; label: string; isRate?: boolean; absolute?: boolean }) {
  if (previous === 0 && current === 0) {
    return <span className="text-[10px] text-gray-400">{label}: no data</span>;
  }
  if (previous === 0 && !absolute) {
    return <span className="text-[10px] text-green-500">{label}: +∞%</span>;
  }
  
  const diff = current - previous;
  if (absolute) {
    const isUp = diff > 0;
    const isDown = diff < 0;
    const Icon = isUp ? TrendingUp : isDown ? TrendingDown : Minus;
    const color = isUp ? "#16A34A" : isDown ? "#DC2626" : "var(--text-muted)";
    const sign = diff > 0 ? '+' : '';
    return (
      <span className="flex items-center gap-1" style={{ color }}>
        <Icon size={9} />
        <span className="text-[10px] font-medium">{label}: {sign}{diff}</span>
      </span>
    );
  }

  const pct = isRate ? diff : ((diff / previous) * 100);
  const isUp = pct > 0;
  const isDown = pct < 0;
  const Icon = isUp ? TrendingUp : isDown ? TrendingDown : Minus;
  const color = isUp ? "#16A34A" : isDown ? "#DC2626" : "var(--text-muted)";
  
  const pctStr = `${pct >= 0 ? '+' : ''}${pct.toFixed(1)}%`;
  
  return (
    <span className="flex items-center gap-1" style={{ color }}>
      <Icon size={9} />
      <span className="text-[10px] font-medium">{label}: {pctStr}</span>
    </span>
  );
}

export function KpiCards({ data }: KpiCardsProps) {
  // Tracks the KPI card whose detail modal is currently open.
  const [selected, setSelected] = useState<{ label: string; value: string; icon: typeof Users } | null>(null);

  // Materialize the display value (e.g. "92%" or "128") per KPI definition.
  const items = KPI_DEFS.map((def) => {
    const raw = data[def.key];
    const value = def.suffix ? `${raw}${def.suffix}` : String(raw);
    return { ...def, value };
  });

  return (
    <>
      <div>
        <p className="font-semibold text-[15px] mb-3" style={{ color: "var(--title)" }}>KPI Cards</p>
        {/* Clicking a card opens the detail modal for that KPI. */}
        <div className="flex flex-wrap gap-4">
          {items.map((k) => {
            const Icon = k.icon;
            const current = data[k.key as keyof KpiData] as number;
            const yesterday = (k.compareKey ? data[k.compareKey as keyof KpiData] : undefined) as number | undefined;
            const lastMonth = (k.monthlyKey ? data[k.monthlyKey as keyof KpiData] : undefined) as number | undefined;
            const isRate = k.isRate;
            const isAbsolute = k.absolute;
            
            return (
              <div
                key={k.label}
                onClick={() => setSelected({ label: k.label, value: k.value, icon: k.icon })}
                className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-4 flex items-center gap-4 flex-1 min-w-[220px] cursor-pointer transition-all duration-200 hover:shadow-[0_8px_20px_-4px_rgba(0,0,0,0.15)] hover:scale-[1.02]"
                style={{ backgroundColor: "var(--card)" }}
              >
                <div className="w-[55px] h-[55px] rounded-full flex items-center justify-center shrink-0" style={{ backgroundColor: k.accent ? `${k.accent}18` : "var(--icon-bg)" }}>
                  <Icon size={24} color={k.accent || "#56483B"} strokeWidth={1.8} />
                </div>
                <div className="flex flex-col gap-1 flex-1 min-w-0">
                  <p className="text-[13px]" style={{ color: "var(--text-muted)" }}>{k.label}</p>
                  <p className="text-[28px] font-semibold leading-none" style={{ color: k.accent || "var(--text)" }}>{k.value}</p>
                  {(yesterday !== undefined || lastMonth !== undefined) && (
                    <div className="flex flex-wrap gap-2 mt-1">
                      {yesterday !== undefined && (
                        <ComparisonText 
                          current={current} 
                          previous={yesterday} 
                          label={k.compareLabel || "vs yesterday"} 
                          isRate={isRate}
                          absolute={isAbsolute}
                        />
                      )}
                      {lastMonth !== undefined && (
                        <ComparisonText 
                          current={current} 
                          previous={lastMonth} 
                          label={k.monthlyLabel || "vs last month"}
                          isRate={isRate}
                          absolute={isAbsolute}
                        />
                      )}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {selected && <DetailModal {...selected} onClose={() => setSelected(null)} />}
    </>
  );
}
