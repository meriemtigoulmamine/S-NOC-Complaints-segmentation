// Operations chart card: bar chart of operations either by type (prop data)
// or by region (fetched on demand), with a toggle button and a legend.
import { useState, useEffect } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, Cell, ResponsiveContainer } from 'recharts';
import { dashboardApi } from '../api/dashboard';
import type { OperationTypeCount } from '../types';

interface OperationsByTypeCardProps {
  data: OperationTypeCount[];
}

// Fixed colors for known operation types; any other name falls back below.
const OP_TYPE_COLORS: Record<string, string> = {
  password_reset: "#56483B",
  lock: "#B38F6F",
  vpn_create: "#C18D39",
  unlock: "#2563EB",
  otp_update: "#16A34A",
  escalation: "#D0004B",
};

// Palette cycled for operation names without a dedicated color.
const FALLBACK_COLORS = ["#AD9E89", "#8B7D6B", "#6B5D4B", "#4B3D2B", "#3B82F6", "#16A34A"];

// Pick the fixed color for a known name, otherwise cycle the fallback list.
function getColor(name: string, index: number): string {
  return OP_TYPE_COLORS[name] || FALLBACK_COLORS[index % FALLBACK_COLORS.length];
}

export function OperationsByTypeCard({ data: _data }: OperationsByTypeCardProps) {
  // 'type' uses the prop data; 'region' uses regionData fetched from the API.
  const [mode, setMode] = useState<'type' | 'region'>('type');
  const [regionData, setRegionData] = useState<OperationTypeCount[]>([]);
  const data = mode === 'type' ? _data : regionData;

  // Fetch the region breakdown once when the card mounts.
  useEffect(() => {
    dashboardApi.getOperationsByRegion().then(setRegionData).catch(() => {});
  }, []);

  return (
    <div className="rounded-2xl shadow-[0_6px_20px_-8px_rgba(58,77,233,0.15)] border p-5 flex-1 min-w-[300px]" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
      <div className="flex items-center justify-between mb-4">
        <p className="font-semibold text-[15px]" style={{ color: "var(--title)" }}>
          Operations {mode === 'type' ? 'by Type' : 'by Region'}
        </p>
        {/* Toggle between the type and region views. */}
        <button
          onClick={() => setMode(mode === 'type' ? 'region' : 'type')}
          className="text-[11px] px-3 py-1 rounded-full font-medium border transition-colors"
          style={{ backgroundColor: "var(--card)", borderColor: "var(--border)", color: "var(--text)" }}
        >
          {mode === 'type' ? 'Switch to Region' : 'Switch to Type'}
        </button>
      </div>
      <div className="h-[180px]">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} barSize={22}>
            <CartesianGrid vertical={false} stroke="var(--border)" />
            <XAxis dataKey="name" tick={false} axisLine={false} tickLine={false} />
            <YAxis tick={{ fontSize: 11, fill: "var(--text)" }} axisLine={false} tickLine={false} />
            <Tooltip
              cursor={{ fill: "rgba(0,0,0,0.03)" }}
              contentStyle={{ borderRadius: 10, border: "1px solid var(--border)", fontSize: 12, backgroundColor: "var(--card)", color: "var(--text)" }}
            />
            <Bar dataKey="count" radius={[8, 8, 0, 0]}>
              {data.map((entry, i) => (
                <Cell key={i} fill={getColor(entry.name, i)} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1.5 mt-3 justify-center">
        {data.map((item, i) => (
          <div key={item.name} className="flex items-center gap-1.5 text-[11px]" style={{ color: "var(--text)" }}>
            <span className="w-[7px] h-[7px] rounded-full shrink-0" style={{ backgroundColor: getColor(item.name, i) }} />
            {item.name}
          </div>
        ))}
      </div>
    </div>
  );
}
