// Recent Activity card: a scrollable table of the latest executed operations
// (time, operation type, truncated account id, and colored status pill).
import type { OperationLog } from '../types';

interface RecentActivityCardProps {
  data: OperationLog[];
}

// Format an ISO date string as a short HH:MM:SS time.
function formatTime(dateStr: string): string {
  const d = new Date(dateStr);
  return d.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

// Colored status label: green for success, red styling otherwise.
function StatusPill({ status }: { status: string }) {
  const ok = status === "success";
  return (
    <span
      className="text-[11px] font-medium"
      style={{ color: ok ? "var(--color-success)" : "var(--color-danger)" }}
    >
      {ok ? "Success" : status.charAt(0).toUpperCase() + status.slice(1)}
    </span>
  );
}

export function RecentActivityCard({ data }: RecentActivityCardProps) {
  return (
    <div className="rounded-2xl shadow-[0_6px_20px_-8px_rgba(58,77,233,0.15)] border p-5 flex-1 min-w-[320px]" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
      <p className="font-semibold text-[15px] mb-4" style={{ color: "var(--title)" }}>Recent Activity</p>
      {/* Scrollable table of recent operations. */}
      <div className="max-h-[250px] overflow-y-auto">
        <table className="w-full text-[12px]">
          <thead className="sticky top-0" style={{ backgroundColor: "var(--card)" }}>
            <tr className="text-left" style={{ color: "var(--title)" }}>
              <th className="font-normal pb-2">Time</th>
              <th className="font-normal pb-2">Operation</th>
              <th className="font-normal pb-2">POS/OTP</th>
              <th className="font-normal pb-2 text-right pr-4">Status</th>
            </tr>
          </thead>
          <tbody>
            {data.map((row) => (
              <tr key={row.id} style={{ borderTop: "1px solid var(--border)" }}>
                <td className="py-2.5" style={{ color: "var(--text)" }}>{formatTime(row.created_at)}</td>
                <td className="py-2.5" style={{ color: "var(--text)" }}>{row.operation_type}</td>
                <td className="py-2.5" style={{ color: "var(--text)" }}>{row.account_id?.slice(0, 8) || "—"}</td>
                <td className="py-2.5 text-right pr-4"><StatusPill status={row.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
