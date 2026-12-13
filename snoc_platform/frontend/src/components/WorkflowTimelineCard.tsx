// Email trend timeline card: line chart of emails received either per day
// (prop data) or per hour (fetched on demand), with a day/hour toggle and
// adapted axis tick formatting for each mode.
import { useState, useEffect } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { dashboardApi } from '../api/dashboard';
import type { EmailTrendItem, HourlyTrendItem } from '../types';

interface WorkflowTimelineCardProps {
  data: EmailTrendItem[];
}

export function WorkflowTimelineCard({ data }: WorkflowTimelineCardProps) {
  // 'day' uses the prop data; 'hour' uses the hourly series from the API.
  const [mode, setMode] = useState<'day' | 'hour'>('day');
  const [hourly, setHourly] = useState<HourlyTrendItem[]>([]);

  // Fetch the hourly distribution once when the card mounts.
  useEffect(() => {
    dashboardApi.getEmailTrendHourly().then(setHourly).catch(() => {});
  }, []);

  return (
    <div className="rounded-2xl shadow-[0_6px_20px_-8px_rgba(58,77,233,0.15)] border p-5 flex-1 min-w-[300px]" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
      <div className="flex items-center justify-between mb-4">
        <p className="font-semibold text-[15px]" style={{ color: "var(--title)" }}>
          {mode === 'day' ? 'Emails Received per Day' : 'Distribution per Hour'}
        </p>
        {/* Toggle between per-day and per-hour views. */}
        <button
          onClick={() => setMode(mode === 'day' ? 'hour' : 'day')}
          className="text-[11px] px-3 py-1 rounded-full font-medium border transition-colors"
          style={{
            backgroundColor: "var(--card)",
            borderColor: "var(--border)",
            color: "var(--text)",
          }}
        >
          {mode === 'day' ? 'Switch to Hour' : 'Switch to Day'}
        </button>
      </div>
      {/* Line chart of the selected series; X ticks differ per mode. */}
      <ResponsiveContainer width="100%" height={260}>
        <LineChart
          data={mode === 'day' ? data : hourly}
          margin={{ top: 5, right: 10, left: -20, bottom: 0 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
          {mode === 'day' ? (
            <XAxis dataKey="date" tick={{ fontSize: 11, fill: "var(--text-muted)" }} tickFormatter={(v) => v.slice(5)} />
          ) : (
            <XAxis dataKey="hour" tick={{ fontSize: 11, fill: "var(--text-muted)" }} tickFormatter={(v) => `${v}:00`} />
          )}
          <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "var(--text-muted)" }} />
          <Tooltip
            contentStyle={{ backgroundColor: "var(--card)", border: "1px solid var(--border)", borderRadius: 8, fontSize: 12 }}
            labelFormatter={(label) => mode === 'day' ? `Date: ${label}` : `${label}:00`}
            formatter={(value: number) => [value, "Emails"]}
          />
          <Line type="monotone" dataKey="count" stroke="#3B82F6" strokeWidth={2} dot={{ r: 3 }} activeDot={{ r: 5 }} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
