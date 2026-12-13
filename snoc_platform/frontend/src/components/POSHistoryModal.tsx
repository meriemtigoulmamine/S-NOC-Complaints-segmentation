import { useEffect, useState } from 'react';
import { X, CheckCircle, XCircle, Clock } from 'lucide-react';
import { POSStatusBadge } from './POSStatusBadge';
import { operationsApi } from '../api/operations';
import type { POSAccount, OperationHistory, OperationLog } from '../types';

interface POSHistoryModalProps {
  account: POSAccount;
  onClose: () => void;
}

// Converts a backend operation log into the timeline entry shape
// (operation_type like "password_reset" -> "Password Reset")
function opLogToHistory(op: OperationLog): OperationHistory {
  return {
    id: op.id,
    date: op.created_at,
    operation: op.operation_type.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()),
    status: (op.status === 'success' ? 'success' : op.status === 'failed' ? 'failed' : 'pending') as 'success' | 'failed' | 'pending',
    performed_by: op.performed_by || 'system',
    details: op.details ? JSON.stringify(op.details) : undefined,
  };
}

function formatTime(dateStr: string): string {
  const d = new Date(dateStr);
  return d.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit" });
}

function formatDate(dateStr: string): string {
  const d = new Date(dateStr);
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

// Modal showing the operation timeline for one POS account, fetched from the API
// on open; closes on backdrop click or Escape
export function POSHistoryModal({ account, onClose }: POSHistoryModalProps) {
  const [history, setHistory] = useState<OperationHistory[]>([]);

  // Fetch the account's operations whenever the POS code changes
  useEffect(() => {
    operationsApi.getForAccount(account.pos_code)
      .then((ops) => setHistory(ops.map(opLogToHistory)))
      .catch(() => setHistory([]));
  }, [account.pos_code]);

  // Close the modal when Escape is pressed
  useEffect(() => {
    const handleEsc = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />

      <div
        className="relative w-full max-w-[520px] max-h-[80vh] rounded-2xl shadow-2xl overflow-hidden flex flex-col"
        style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)" }}
      >
        <div className="flex items-center justify-between px-6 py-4" style={{ borderBottom: "1px solid var(--border)" }}>
          <div className="flex items-center gap-3">
            <div className="flex flex-col">
              <div className="flex items-center gap-2">
                <span className="font-mono text-[15px] font-bold" style={{ color: "var(--text)" }}>{account.pos_code}</span>
                <POSStatusBadge status={account.status} />
              </div>
              <span className="text-[12px]" style={{ color: "var(--text-muted)" }}>{account.pos_name} — {account.region}</span>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-lg flex items-center justify-center transition-colors duration-200 cursor-pointer"
            style={{ color: "var(--text-muted)" }}
            onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
            onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
          >
            <X size={18} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider mb-4" style={{ color: "var(--text-muted)" }}>Operation History</p>
          <div className="relative">
            <div className="absolute left-[11px] top-2 bottom-2 w-[1px]" style={{ backgroundColor: "var(--border)" }} />

            {history.length === 0 && (
              <p className="text-[13px] text-center py-8" style={{ color: "var(--text-muted)" }}>No operations recorded yet.</p>
            )}

            {history.map((item) => (
              <div key={item.id} className="relative flex gap-4 pb-5 last:pb-0">
                <div className="relative z-10 shrink-0">
                  {item.status === "success" && (
                    <div className="w-6 h-6 rounded-full flex items-center justify-center" style={{ backgroundColor: "#DCFCE7" }}>
                      <CheckCircle size={14} color="#16A34A" />
                    </div>
                  )}
                  {item.status === "failed" && (
                    <div className="w-6 h-6 rounded-full flex items-center justify-center" style={{ backgroundColor: "#FEE2E2" }}>
                      <XCircle size={14} color="#DC2626" />
                    </div>
                  )}
                  {item.status === "pending" && (
                    <div className="w-6 h-6 rounded-full flex items-center justify-center" style={{ backgroundColor: "#FEF3C7" }}>
                      <Clock size={14} color="#F59E0B" />
                    </div>
                  )}
                </div>

                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[13px] font-medium" style={{ color: "var(--text)" }}>{item.operation}</span>
                    <span className="text-[11px] shrink-0" style={{ color: "var(--text-muted)" }}>{formatDate(item.date)} {formatTime(item.date)}</span>
                  </div>
                  <p className="text-[12px] mt-0.5" style={{ color: "var(--text-muted)" }}>{item.details}</p>
                  <p className="text-[11px] mt-1" style={{ color: "var(--text-muted)" }}>by {item.performed_by}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="px-6 py-3" style={{ borderTop: "1px solid var(--border)", backgroundColor: "var(--bg)" }}>
          <div className="flex items-center justify-between text-[11px]" style={{ color: "var(--text-muted)" }}>
            <span>Owner: {account.owner}</span>
            <span>{account.complaint_count} complaints recorded</span>
          </div>
        </div>
      </div>
    </div>
  );
}
