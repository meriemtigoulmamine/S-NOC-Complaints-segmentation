// AI Insights card: shows three insight values (with rotating icons) and a
// button that downloads the daily AI report as a PDF via generatePDF().
import { Users, MapPin, Grid3x3, Download } from 'lucide-react';
import { generatePDF } from '../utils/generatePDF';
import type { InsightItem } from '../types';

interface InsightsCardProps {
  data: InsightItem[];
}

// Icons assigned to the insight tiles by position (falls back to Users).
const ICON_MAP = [Users, MapPin, Grid3x3];

export function InsightsCard({ data }: InsightsCardProps) {
  return (
    <div className="rounded-2xl shadow-[0_6px_20px_-8px_rgba(58,77,233,0.15)] border p-5 flex-1 min-w-[320px]" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
      {/* Header with the PDF report download button. */}
      <div className="flex items-center justify-between mb-4">
        <p className="font-semibold text-[15px]" style={{ color: "var(--title)" }}>AI Insights & Daily AI Report</p>
        <button
          onClick={() => generatePDF()}
          className="flex items-center gap-2 text-[11px] font-medium border rounded-md px-3 py-2 cursor-pointer transition-all duration-200"
          style={{ borderColor: "var(--title)", color: "var(--title)" }}
          onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
          onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
        >
          <Download size={13} /> Download report (PDF)
        </button>
      </div>
      {/* Three insight tiles, each with icon, value, and label. */}
      <div className="grid grid-cols-3 gap-3">
        {data.map((it, i) => {
          const Icon = ICON_MAP[i] || Users;
          return (
            <div key={it.label} className="rounded-xl p-3 flex flex-col gap-6" style={{ backgroundColor: "var(--icon-bg)" }}>
              <div className="w-9 h-9 rounded-full flex items-center justify-center" style={{ backgroundColor: "var(--card)" }}>
                <Icon size={16} color="#56483B" />
              </div>
              <div>
                <p className="text-[17px] font-semibold" style={{ color: "var(--text)" }}>{it.value}</p>
                <p className="text-[11px]" style={{ color: "var(--text)" }}>{it.label}</p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
