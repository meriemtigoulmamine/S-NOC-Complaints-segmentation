// Email volume card: an area chart of incoming emails over a selectable
// period (hour/day/week/month) fetched from the analytics API, with a
// period switcher, peak subtitle, and a custom tooltip.
import { useState, useEffect, useCallback } from 'react';
import {
  AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer
} from 'recharts';
import { analyticsApi } from '../api/analytics';
import type { HourlyVolumeData } from '../types';
import { useTheme } from '../context/ThemeContext';

// Selectable aggregation window for the chart.
type Period = 'hour' | 'day' | 'week' | 'month';

// Footer caption under the chart for each period.
const PERIOD_LABELS: Record<Period, string> = {
  hour: 'Last Hour',
  day: 'Today',
  week: 'This Week',
  month: 'This Month',
};

// Themed tooltip shown when hovering a point of the area chart.
function BlueTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div
      className="rounded-2xl px-3 py-2 text-xs shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)]"
      style={{ backgroundColor: 'var(--card)', border: '1px solid var(--border)' }}
    >
      <p className="font-semibold mb-0.5" style={{ color: 'var(--text)' }}>{label}</p>
      <p style={{ color: 'var(--color-info)' }}>{payload[0].value} emails</p>
    </div>
  );
}

export default function HourlyVolumeCard() {
  const { dark } = useTheme();
  const [period, setPeriod] = useState<Period>('day');
  const [data, setData] = useState<HourlyVolumeData | null>(null);
  const [loading, setLoading] = useState(true);
  const [animKey, setAnimKey] = useState(0);

  // Refetch the volume data whenever the selected period changes.
  useEffect(() => {
    setLoading(true);
    analyticsApi.getHourlyVolume(period)
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, [period]);

  // Bump animKey on period change to re-trigger the fade-in animation.
  const handlePeriodChange = useCallback((p: Period) => {
    setAnimKey((k) => k + 1);
    setPeriod(p);
  }, []);

  // Loading or no-data state: show a skeleton block instead of the chart.
  if (loading || !data) {
    return (
      <div className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-5" style={{ backgroundColor: 'var(--card)' }}>
        <div className="h-6 w-48 rounded-lg animate-pulse mb-4" style={{ backgroundColor: 'var(--border)' }} />
        <div className="h-[240px] rounded-xl animate-pulse" style={{ backgroundColor: 'var(--border)' }} />
      </div>
    );
  }

  const peakSubtitle = period === 'hour'
    ? `Peak: ${data.peak_label} (${data.peak_count} emails)`
    : `Peak: ${data.peak_label} (${data.peak_count} emails) — ${period === 'day' ? 'today' : 'daily avg'}`;

  return (
    <div className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-5" style={{ backgroundColor: 'var(--card)' }}>
      {/* Header: title, peak subtitle, total count, and period switcher. */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
        <div>
          <p className="font-semibold text-[15px]" style={{ color: 'var(--title)' }}>Email Volume</p>
          <p className="text-[12px] mt-0.5" style={{ color: 'var(--text-muted)' }}>
            {peakSubtitle}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-[11px] font-medium" style={{ color: 'var(--text-muted)' }}>
            {data.total.toLocaleString()} total
          </span>
          <div className="flex items-center p-0.5 rounded-xl" style={{ backgroundColor: 'var(--input-bg)' }}>
            {(['hour', 'day', 'week', 'month'] as Period[]).map((p) => (
              <button
                key={p}
                onClick={() => handlePeriodChange(p)}
                className="px-3 py-1 text-[11px] font-semibold rounded-lg capitalize transition-all cursor-pointer"
                style={{
                  backgroundColor: period === p ? 'var(--card)' : 'transparent',
                  color: period === p ? 'var(--color-info)' : 'var(--text-muted)',
                }}
              >
                {p}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Area chart keyed by animKey so it fades in on period switch. */}
      <div key={animKey} className="h-[240px] animate-fade-in">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data.data}>
            <defs>
              <linearGradient id="emailBlueGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="var(--color-info)" stopOpacity={0.3} />
                <stop offset="95%" stopColor="var(--color-info)" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} stroke={dark ? '#2a2a2b' : '#f0f0f0'} />
            <XAxis
              dataKey="label"
              tick={{ fontSize: 10, fill: 'var(--text-muted)' }}
              axisLine={false}
              tickLine={false}
              interval={period === 'hour' ? 0 : period === 'day' ? 1 : 3}
            />
            <YAxis
              tick={{ fontSize: 10, fill: 'var(--text-muted)' }}
              axisLine={false}
              tickLine={false}
              width={35}
            />
            <Tooltip
              content={<BlueTooltip />}
              cursor={{ stroke: 'var(--color-info)', strokeWidth: 1, strokeDasharray: '4 4' }}
            />
            <Area
              type="monotone"
              dataKey="count"
              stroke="var(--color-info)"
              strokeWidth={2}
              fill="url(#emailBlueGrad)"
              activeDot={{
                r: 6,
                fill: 'var(--color-info)',
                stroke: 'var(--card)',
                strokeWidth: 2,
              }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      <p className="text-[10px] mt-2 text-center" style={{ color: 'var(--text-muted)' }}>
        {PERIOD_LABELS[period]}
      </p>
    </div>
  );
}
