import { useState, useMemo, useRef, useEffect, useCallback } from 'react';
import {
  Calendar as CalendarIcon, ChevronDown,
  Download, X, ChevronLeft, ChevronRight, ChevronUp
} from 'lucide-react';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer,
  PieChart, Pie, Cell
} from 'recharts';
import { analyticsApi } from '../api/analytics';
import type {
  AnalyticsData, RegionalData, EscalationAnalytics,
  SuccessFailureData, TopPosData
} from '../types';
import { useTheme } from '../context/ThemeContext';
import HourlyVolumeCard from './HourlyVolumeCard';
import { generateAnalyticsPDF } from '../utils/generateAnalyticsPDF';
import { generateAnalyticsCSV } from '../utils/generateAnalyticsCSV';

type TimeRange = 'day' | 'month' | 'year';

const ALLOWED_REGIONS = ['Est', 'Ouest', 'Sud', 'Centre'];

// Custom tooltip for Recharts charts: shows the axis label and every series value
function ChartTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-2xl px-3 py-2 text-xs shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)]" style={{ backgroundColor: 'var(--card)', border: '1px solid var(--border)' }}>
      <p className="font-semibold mb-1" style={{ color: 'var(--text)' }}>{label}</p>
      {payload.map((p: any, i: number) => (
        <p key={i} style={{ color: p.color || 'var(--text-muted)' }}>{p.name}: {p.value}</p>
      ))}
    </div>
  );
}

// Analytics dashboard page: KPI cards, hourly volume, regional performance, escalation
// analysis, success/failure charts, plus PDF and CSV export via the analytics API
export default function AnalyticsPage() {
  const { dark } = useTheme();
  // Time range (day/month/year), year, and date selection driving the primary data fetch
  const [timeRange, setTimeRange] = useState<TimeRange>('month');
  const [selectedYear, setSelectedYear] = useState<number>(2026);
  const [selectedDate, setSelectedDate] = useState<Date>(new Date(2026, 3, 22));
  // Primary analytics payload and its loading state
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);

  // Calendar picker state: open flag, month displayed in the picker, outside-click ref
  const [isCalendarOpen, setIsCalendarOpen] = useState(false);
  const [calendarViewDate, setCalendarViewDate] = useState<Date>(new Date(2026, 3, 1));
  const calendarRef = useRef<HTMLDivElement>(null);

  // KPI card currently expanded to reveal its detail line (null = none)
  const [selectedKpi, setSelectedKpi] = useState<string | null>(null);

  // Secondary analytics datasets, each loaded once on mount from its own endpoint
  const [regional, setRegional] = useState<RegionalData[]>([]);
  const [escalations, setEscalations] = useState<EscalationAnalytics | null>(null);
  const [successFailure, setSuccessFailure] = useState<SuccessFailureData[]>([]);
  const [topPos, setTopPos] = useState<TopPosData[]>([]);

  // Close the calendar picker when clicking anywhere outside of it
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (calendarRef.current && !calendarRef.current.contains(event.target as Node)) {
        setIsCalendarOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Fetch the primary analytics payload whenever the time range or year changes
  useEffect(() => {
    setLoading(true);
    analyticsApi.get(timeRange, selectedYear)
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, [timeRange, selectedYear]);

  // Load the remaining analytics sections (regional, escalations, success/failure, top POS)
  useEffect(() => {
    Promise.all([
      analyticsApi.getRegional().catch(() => []),
      analyticsApi.getEscalations().catch(() => null),
      analyticsApi.getSuccessFailure().catch(() => []),
      analyticsApi.getTopPos().catch(() => []),
    ]).then(([reg, esc, sf, tp]) => {
      setRegional(reg);
      setEscalations(esc);
      setSuccessFailure(sf);
      setTopPos(tp);
    });
  }, []);

  // Derive the KPI card values and the date-range label shown in the filter bar
  const metrics = useMemo(() => {
    if (!data) return null;
    return {
      aiResolutionRate: data.ai_resolution_rate,
      aiTrend: data.ai_trend,
      avgResponseTime: data.avg_response_time,
      peakHour: data.peak_hour,
      totalEmails: data.total_operations.toLocaleString(),
      escalationRate: `${data.escalation_rate}%`,
      escalationRateRaw: data.escalation_rate,
      dateRangeLabel: data.date_range_label,
    };
  }, [data]);

  // Only render regions known to the system (Est, Ouest, Sud, Centre)
  const filteredRegional = useMemo(() => {
    return regional.filter((r) => ALLOWED_REGIONS.includes(r.region));
  }, [regional]);

  const handleTimeRangeChange = useCallback((range: TimeRange) => {
    setTimeRange(range);
  }, []);

  const handleExportReport = () => {
    generateAnalyticsPDF({
      data,
      regional,
      escalations,
      successFailure,
      topPos,
    });
  };

  const handleExportCSV = () => {
    generateAnalyticsCSV({
      data,
      regional,
      escalations,
      successFailure,
      topPos,
    });
  };

  // Calendar grid math: number of days in the displayed month and the weekday of its 1st
  const daysInMonth = new Date(calendarViewDate.getFullYear(), calendarViewDate.getMonth() + 1, 0).getDate();
  const firstDayIndex = new Date(calendarViewDate.getFullYear(), calendarViewDate.getMonth(), 1).getDay();

  // Picking a day switches the page to the "day" time range for that date
  const handleSelectDateFromCalendar = (day: number) => {
    const newDate = new Date(calendarViewDate.getFullYear(), calendarViewDate.getMonth(), day);
    setSelectedDate(newDate);
    setSelectedYear(newDate.getFullYear());
    handleTimeRangeChange('day');
    setIsCalendarOpen(false);
  };

  // Skeleton placeholder while the primary data is loading or missing
  if (loading || !metrics) {
    return (
      <div className="flex flex-col gap-8">
        <div className="h-16 rounded-2xl animate-pulse" style={{ backgroundColor: "var(--border)" }} />
        <div className="flex flex-wrap gap-4">
          {[...Array(4)].map((_, i) => <div key={i} className="h-28 rounded-2xl animate-pulse flex-1 min-w-[220px]" style={{ backgroundColor: "var(--border)" }} />)}
        </div>
        <div className="h-72 rounded-2xl animate-pulse" style={{ backgroundColor: "var(--border)" }} />
      </div>
    );
  }

  // Small reusable section heading
  const sectionTitle = (title: string) => (
    <p className="font-semibold text-[15px] mb-3" style={{ color: "var(--title)" }}>{title}</p>
  );

  return (
    <div className="flex flex-col gap-8">
      {/* Filter Bar */}
      <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-4 p-4 rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)]" style={{ backgroundColor: "var(--card)" }}>
        {/* Day / month / year range switcher (segmented control) */}
        <div className="flex items-center p-1 rounded-2xl" style={{ backgroundColor: "var(--input-bg)" }}>
          {(['day', 'month', 'year'] as TimeRange[]).map((range) => (
            <button
              key={range}
              onClick={() => handleTimeRangeChange(range)}
              className="px-4 py-1.5 text-xs font-semibold rounded-xl capitalize transition-all cursor-pointer"
              style={{
                backgroundColor: timeRange === range ? "var(--card)" : "transparent",
                color: timeRange === range ? "var(--text)" : "var(--text-muted)",
              }}
            >
              {range}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-3 relative">
          {/* Year selector: changing it keeps the selected day/month */}
          <div className="relative">
            <select
              value={selectedYear}
              onChange={(e) => {
                const year = parseInt(e.target.value, 10);
                setSelectedYear(year);
                setSelectedDate(new Date(year, selectedDate.getMonth(), selectedDate.getDate()));
                setCalendarViewDate(new Date(year, calendarViewDate.getMonth(), 1));
              }}
              className="appearance-none text-xs font-semibold py-2 pl-3 pr-8 rounded-xl focus:outline-none cursor-pointer"
              style={{ backgroundColor: "var(--input-bg)", border: "1px solid var(--border)", color: "var(--text)" }}
            >
              {[2026, 2025, 2024, 2023, 2022].map((yr) => (
                <option key={yr} value={yr}>{yr}</option>
              ))}
            </select>
            <ChevronDown size={14} className="absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none" style={{ color: "var(--text-muted)" }} />
          </div>

          <div className="relative" ref={calendarRef}>
            <button
              onClick={() => setIsCalendarOpen(!isCalendarOpen)}
              className="flex items-center gap-2 text-xs font-semibold px-3.5 py-2 rounded-xl transition-colors cursor-pointer"
              style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }}
            >
              <CalendarIcon size={14} style={{ color: "var(--title)" }} />
              <span>{metrics.dateRangeLabel}</span>
              <ChevronDown size={12} className="ml-1" style={{ color: "var(--text-muted)" }} />
            </button>

            {isCalendarOpen && (
              <div className="absolute right-0 top-12 z-50 w-72 rounded-2xl shadow-[0_8px_24px_-6px_rgba(0,0,0,0.15)] p-4" style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)" }}>
                <div className="flex items-center justify-between mb-3 pb-2" style={{ borderBottom: "1px solid var(--border)" }}>
                  <span className="text-xs font-bold" style={{ color: "var(--text)" }}>
                    {calendarViewDate.toLocaleDateString('en-US', { month: 'long', year: 'numeric' })}
                  </span>
                  <div className="flex items-center gap-1">
                    <button onClick={() => setCalendarViewDate(new Date(calendarViewDate.getFullYear(), calendarViewDate.getMonth() - 1, 1))} className="p-1 rounded-xl transition-colors cursor-pointer" style={{ color: "var(--text-muted)" }} onMouseEnter={(e) => e.currentTarget.style.backgroundColor = "var(--icon-bg)"} onMouseLeave={(e) => e.currentTarget.style.backgroundColor = "transparent"}>
                      <ChevronLeft size={16} />
                    </button>
                    <button onClick={() => setCalendarViewDate(new Date(calendarViewDate.getFullYear(), calendarViewDate.getMonth() + 1, 1))} className="p-1 rounded-xl transition-colors cursor-pointer" style={{ color: "var(--text-muted)" }} onMouseEnter={(e) => e.currentTarget.style.backgroundColor = "var(--icon-bg)"} onMouseLeave={(e) => e.currentTarget.style.backgroundColor = "transparent"}>
                      <ChevronRight size={16} />
                    </button>
                    <button onClick={() => setIsCalendarOpen(false)} className="p-1 rounded-xl transition-colors ml-1 cursor-pointer" style={{ color: "var(--text-muted)" }} onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; e.currentTarget.style.color = "var(--text)"; }} onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; e.currentTarget.style.color = "var(--text-muted)"; }}>
                      <X size={16} />
                    </button>
                  </div>
                </div>
                <div className="grid grid-cols-7 text-center text-[10px] font-bold mb-2" style={{ color: "var(--text-muted)" }}>
                  {['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa'].map((d) => (<span key={d}>{d}</span>))}
                </div>
                <div className="grid grid-cols-7 gap-1 text-xs">
                  {Array.from({ length: firstDayIndex }).map((_, i) => (<div key={`empty-${i}`} />))}
                  {Array.from({ length: daysInMonth }).map((_, i) => {
                    const day = i + 1;
                    const isSelected = selectedDate.getDate() === day && selectedDate.getMonth() === calendarViewDate.getMonth() && selectedDate.getFullYear() === calendarViewDate.getFullYear();
                    return (
                      <button key={day} onClick={() => handleSelectDateFromCalendar(day)} className="h-8 rounded-xl font-medium transition-all cursor-pointer" style={{ backgroundColor: isSelected ? 'var(--chart-6)' : 'transparent', color: isSelected ? '#fff' : 'var(--text)' }} onMouseEnter={(e) => { if (!isSelected) e.currentTarget.style.backgroundColor = 'var(--icon-bg)'; }} onMouseLeave={(e) => { if (!isSelected) e.currentTarget.style.backgroundColor = 'transparent'; }}>
                        {day}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          {/* PDF export — generates a report from all loaded analytics data */}
          <button onClick={handleExportReport} className="flex items-center gap-2 text-xs font-semibold px-3.5 py-2 rounded-xl transition-colors shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] cursor-pointer" style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)", color: "var(--text)" }}>
            <Download size={14} style={{ color: "var(--title)" }} /> Export Report
          </button>
          {/* CSV export of the same dataset */}
          <button onClick={handleExportCSV} className="flex items-center gap-2 text-xs font-semibold px-3.5 py-2 rounded-xl transition-colors shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] cursor-pointer" style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)", color: "var(--text)" }}>
            <Download size={14} style={{ color: "var(--title)" }} /> Export CSV
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div>
        {sectionTitle('Key Metrics')}
        <div className="flex flex-wrap gap-4">
          {/* Expandable KPI cards: click a card to reveal its target/detail line */}
          {[
            { key: 'avgResponseTime', label: 'Avg Response Time', value: metrics.avgResponseTime, sub: 'vs previous period' },
            { key: 'peakHour', label: 'Busiest Period', value: metrics.peakHour, sub: 'peak activity' },
            { key: 'totalEmails', label: 'Total Operations', value: metrics.totalEmails, sub: 'this period' },
            { key: 'escalationRate', label: 'Escalation Rate', value: metrics.escalationRate, sub: 'vs previous period', highlight: true },
          ].map((kpi) => {
            const isExpanded = selectedKpi === kpi.key;
            return (
              <div
                key={kpi.key}
                onClick={() => setSelectedKpi(isExpanded ? null : kpi.key)}
                className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-4 flex items-center gap-4 flex-1 min-w-[220px] cursor-pointer transition-all duration-200 relative"
                style={{
                  backgroundColor: "var(--card)",
                  transform: isExpanded ? 'translateY(-2px)' : 'translateY(0)',
                  boxShadow: isExpanded ? '0 8px 20px -4px rgba(0,0,0,0.15)' : undefined,
                }}
                onMouseEnter={(e) => { if (!isExpanded) e.currentTarget.style.transform = 'translateY(-2px)'; e.currentTarget.style.boxShadow = '0 8px 20px -4px rgba(0,0,0,0.15)'; }}
                onMouseLeave={(e) => { if (!isExpanded) e.currentTarget.style.transform = 'translateY(0)'; e.currentTarget.style.boxShadow = '0 4px 10px -4px rgba(0,0,0,0.1)'; }}
              >
                <div className="flex-1 min-w-0">
                  <p className="text-[13px]" style={{ color: "var(--text-muted)" }}>{kpi.label}</p>
                  <p className="text-[28px] font-semibold leading-none mt-1" style={{ color: kpi.highlight ? 'var(--color-warning)' : 'var(--text)' }}>{kpi.value}</p>
                  <p className="text-[10px] mt-1" style={{ color: 'var(--text-muted)' }}>{kpi.sub}</p>
                </div>
                {isExpanded ? <ChevronUp size={14} style={{ color: "var(--text-muted)" }} /> : <ChevronDown size={14} style={{ color: "var(--text-muted)" }} />}
                {isExpanded && (
                  <div className="absolute left-0 right-0 bottom-0 p-4 rounded-b-2xl animate-fade-in" style={{ borderTop: '1px solid var(--border)', backgroundColor: 'var(--card)' }}>
                    <p className="text-[11px]" style={{ color: 'var(--text-muted)' }}>
                      {kpi.key === 'avgResponseTime' && 'Target: under 3.0s'}
                      {kpi.key === 'peakHour' && 'Most operations happen during this window'}
                      {kpi.key === 'totalEmails' && 'Automated by AI'}
                      {kpi.key === 'escalationRate' && `Status: ${metrics.escalationRateRaw > 10 ? 'Above target' : metrics.escalationRateRaw > 5 ? 'Near target' : 'On target'}`}
                    </p>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Hourly Email Volume + Top Problematic POS */}
      <div className="flex flex-wrap gap-5">
        <div className="flex-1 min-w-[300px]">
          {sectionTitle('Hourly Email Volume')}
          <HourlyVolumeCard />
        </div>
        {topPos.length > 0 && (
          <div className="flex-1 min-w-[300px]">
            {sectionTitle('Top Problematic POS')}
            <div className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-5" style={{ backgroundColor: "var(--card)" }}>
              <div className="max-h-[340px] overflow-y-auto">
                <table className="w-full text-[12px]">
                  <thead className="sticky top-0" style={{ backgroundColor: "var(--card)" }}>
                    <tr className="text-left" style={{ color: "var(--title)", borderBottom: '1px solid var(--border)' }}>
                      <th className="font-normal pb-2">#</th>
                      <th className="font-normal pb-2">POS Code</th>
                      <th className="font-normal pb-2">Name</th>
                      <th className="font-normal pb-2">Region</th>
                      <th className="font-normal pb-2">Complaints</th>
                      <th className="font-normal pb-2 text-right pr-4">Recent Ops</th>
                    </tr>
                  </thead>
                  <tbody>
                    {topPos.map((pos, i) => (
                      <tr key={pos.pos_code} style={{ borderTop: '1px solid var(--border)' }}>
                        <td className="py-2.5" style={{ color: 'var(--text-muted)' }}>{i + 1}</td>
                        <td className="py-2.5 font-semibold" style={{ color: 'var(--text)' }}>{pos.pos_code}</td>
                        <td className="py-2.5" style={{ color: 'var(--text)' }}>{pos.pos_name}</td>
                        <td className="py-2.5" style={{ color: 'var(--text-muted)' }}>{pos.region}</td>
                        <td className="py-2.5">
                          <div className="flex items-center gap-2">
                            <div className="w-16 h-2 rounded-full overflow-hidden" style={{ backgroundColor: dark ? '#2a2627' : '#f0f0f0' }}>
                              <div className="h-full rounded-full" style={{ width: `${Math.min(100, pos.complaint_count * 10)}%`, backgroundColor: pos.complaint_count > 5 ? 'var(--color-danger)' : 'var(--color-warning)' }} />
                            </div>
                            <span className="font-semibold" style={{ color: 'var(--text)' }}>{pos.complaint_count}</span>
                          </div>
                        </td>
                        <td className="py-2.5 text-right pr-4" style={{ color: 'var(--text-muted)' }}>{pos.recent_operations}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Regional Performance */}
      {filteredRegional.length > 0 && (
        <div>
          {sectionTitle('Regional Performance')}
          <div className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-5" style={{ backgroundColor: "var(--card)" }}>
            <div className="h-[220px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={filteredRegional} layout="vertical" barSize={18}>
                  <CartesianGrid horizontal={false} stroke={dark ? '#2a2a2b' : '#f0f0f0'} />
                  <XAxis type="number" tick={{ fontSize: 11, fill: 'var(--text-muted)' }} axisLine={false} tickLine={false} />
                  <YAxis type="category" dataKey="region" tick={{ fontSize: 11, fill: 'var(--text-muted)' }} axisLine={false} tickLine={false} width={80} />
                  <Tooltip content={<ChartTooltip />} cursor={{ fill: dark ? 'rgba(255,255,255,0.03)' : 'rgba(0,0,0,0.03)' }} />
                  <Bar dataKey="success" name="Success" stackId="a" fill="var(--color-success)" radius={[0, 0, 0, 0]} />
                  <Bar dataKey="failed" name="Failed" stackId="a" fill="var(--color-danger)" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="flex items-center gap-4 mt-3 text-[11px]">
              <span className="flex items-center gap-1.5"><span className="w-3 h-2 rounded-sm" style={{ backgroundColor: 'var(--color-success)' }} /> Success</span>
              <span className="flex items-center gap-1.5"><span className="w-3 h-2 rounded-sm" style={{ backgroundColor: 'var(--color-danger)' }} /> Failed</span>
            </div>
          </div>
        </div>
      )}

      {/* Escalation Analysis — Pie + Pie */}
      {/* Derives donut segments (escalated vs rest) and per-reason percentages/colors */}
      {escalations && (() => {
        const totalEsc = escalations.total_escalations;
        // Non-escalated = total operations minus escalated ones (clamped at 0)
        const nonEscalated = Math.max(0, (data?.total_operations || 0) - totalEsc);
        const donutData = [
          { name: 'Escalated', value: totalEsc, color: '#F59E0B' },
          { name: 'Other', value: nonEscalated, color: dark ? '#2a2627' : '#E5E7EB' },
        ];
        const REASON_COLORS = ['#DC2626', '#2563EB', '#16A34A', '#F59E0B', '#8B5CF6'];
        const totalReasons = escalations.reasons.reduce((s, r) => s + r.count, 0);
        const reasonsPie = escalations.reasons.map((r, i) => ({
          name: r.reason,
          value: r.count,
          pct: Math.round((r.count / Math.max(1, totalReasons)) * 100),
          color: REASON_COLORS[i % REASON_COLORS.length],
        }));
        return (
          <div>
            {sectionTitle('Escalation Analysis')}
            <div className="flex flex-wrap gap-5">
              {/* Pie Chart — Escalation Rate */}
              <div className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-5 flex-1 min-w-[280px] flex flex-col">
                <p className="font-semibold text-[15px] mb-1" style={{ color: "var(--title)" }}>Escalation Rate</p>
                <p className="text-[12px] mb-4" style={{ color: "var(--text-muted)" }}>Escalated vs total operations</p>
                <div className="flex-1 flex flex-col items-center justify-center">
                  <div className="relative w-[170px] h-[170px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={donutData}
                          dataKey="value"
                          nameKey="name"
                          cx="50%"
                          cy="50%"
                          innerRadius={52}
                          outerRadius={75}
                          startAngle={90}
                          endAngle={-270}
                          stroke="none"
                        >
                          {donutData.map((entry, i) => (
                            <Cell key={i} fill={entry.color} />
                          ))}
                        </Pie>
                        <Tooltip
                          contentStyle={{ borderRadius: 12, border: '1px solid var(--border)', fontSize: 12, backgroundColor: 'var(--card)' }}
                          formatter={(v: number, name: string) => [`${v.toLocaleString()} ops`, name]}
                        />
                      </PieChart>
                    </ResponsiveContainer>
                    <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                      <span className="text-[28px] font-bold" style={{ color: '#F59E0B' }}>{escalations.escalation_rate}%</span>
                      <span className="text-[10px]" style={{ color: 'var(--text-muted)' }}>escalation rate</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-4 mt-3 text-[11px]">
                    <span className="flex items-center gap-1.5"><span className="w-3 h-2 rounded-sm" style={{ backgroundColor: '#F59E0B' }} /> Escalated ({totalEsc})</span>
                    <span className="flex items-center gap-1.5"><span className="w-3 h-2 rounded-sm" style={{ backgroundColor: dark ? '#2a2627' : '#E5E7EB' }} /> Other ({nonEscalated.toLocaleString()})</span>
                  </div>
                  <p className="text-[11px] mt-2" style={{ color: 'var(--color-success)' }}>
                    {escalations.resolved_pct}% resolved
                  </p>
                </div>
              </div>

              {/* Bar Chart — Top Escalation Reasons */}
              <div className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-5 flex-1 min-w-[300px] flex flex-col">
                <p className="font-semibold text-[15px] mb-1" style={{ color: "var(--title)" }}>Top Escalation Reasons</p>
                <p className="text-[12px] mb-4" style={{ color: "var(--text-muted)" }}>Most frequent escalation causes</p>
                <div className="flex-1">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={reasonsPie} layout="vertical" barSize={18}>
                      <CartesianGrid horizontal={false} stroke={dark ? '#2a2a2b' : '#f0f0f0'} />
                      <XAxis type="number" tick={{ fontSize: 11, fill: 'var(--text-muted)' }} axisLine={false} tickLine={false} />
                      <YAxis type="category" dataKey="name" tick={{ fontSize: 11, fill: 'var(--text-muted)' }} axisLine={false} tickLine={false} width={140} />
                      <Tooltip
                        contentStyle={{ borderRadius: 12, border: '1px solid var(--border)', fontSize: 12, backgroundColor: 'var(--card)' }}
                        formatter={(v: number, name: string, props: any) => [`${v} escalations (${props.payload.pct}%)`, name]}
                        cursor={{ fill: dark ? 'rgba(255,255,255,0.03)' : 'rgba(0,0,0,0.03)' }}
                      />
                      <Bar dataKey="value" name="Escalations" radius={[0, 4, 4, 0]}>
                        {reasonsPie.map((entry, i) => (
                          <Cell key={i} fill={entry.color} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          </div>
        );
      })()}

      {/* Success vs Failure */}
      {/* Stacked success/failed/escalated bars per request type */}
      {successFailure.length > 0 && (
        <div>
          {sectionTitle('Success vs Failure by Type')}
          <div className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-5" style={{ backgroundColor: "var(--card)" }}>
            <div className="h-[260px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={successFailure} barSize={20}>
                  <CartesianGrid vertical={false} stroke={dark ? '#2a2a2b' : '#f0f0f0'} />
                  <XAxis dataKey="type" tick={{ fontSize: 10, fill: 'var(--text-muted)' }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 10, fill: 'var(--text-muted)' }} axisLine={false} tickLine={false} />
                  <Tooltip content={<ChartTooltip />} cursor={{ fill: dark ? 'rgba(255,255,255,0.03)' : 'rgba(0,0,0,0.03)' }} />
                  <Bar dataKey="success" name="Success" stackId="a" fill="var(--color-success)" radius={[0, 0, 0, 0]} />
                  <Bar dataKey="failed" name="Failed" stackId="a" fill="var(--color-danger)" radius={[0, 0, 0, 0]} />
                  <Bar dataKey="escalated" name="Escalated" stackId="a" fill="var(--color-warning)" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="flex items-center gap-4 mt-3 text-[11px]">
              <span className="flex items-center gap-1.5"><span className="w-3 h-2 rounded-sm" style={{ backgroundColor: 'var(--color-success)' }} /> Success</span>
              <span className="flex items-center gap-1.5"><span className="w-3 h-2 rounded-sm" style={{ backgroundColor: 'var(--color-danger)' }} /> Failed</span>
              <span className="flex items-center gap-1.5"><span className="w-3 h-2 rounded-sm" style={{ backgroundColor: 'var(--color-warning)' }} /> Escalated</span>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}
