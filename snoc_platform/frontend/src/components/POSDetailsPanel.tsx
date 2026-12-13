import { Phone, Mail, Calendar, Cpu, Wrench, User, Lock, KeyRound, Smartphone, Globe } from "lucide-react";
import { POSStatusBadge } from "./POSStatusBadge";
import type { POSAccount } from "../data/mockAccounts";

interface POSDetailsPanelProps {
  account: POSAccount;
  onExecute?: (tab: string, posCode: string) => void;
}

// Account fields shown in the details grid (values are read from the account by key)
const fields = [
  { key: "owner", label: "Owner", icon: User },
  { key: "phone", label: "Phone", icon: Phone },
  { key: "email", label: "Email", icon: Mail },
  { key: "createdAt", label: "Created", icon: Calendar },
  { key: "firmwareVersion", label: "Firmware", icon: Cpu },
  { key: "lastMaintenance", label: "Last Maintenance", icon: Wrench },
];

// Quick actions that navigate to the execute page with the tab + POS code prefilled
const EXECUTE_ACTIONS = [
  { tab: "unlock", label: "Unlock Account", icon: Lock, color: "#DC2626" },
  { tab: "password", label: "Reset Password", icon: KeyRound, color: "#F59E0B" },
  { tab: "otp", label: "Update OTP", icon: Smartphone, color: "#2563EB" },
  { tab: "vpn", label: "Create VPN", icon: Globe, color: "#16A34A" },
];

// Inline details panel rendered as a table row (colSpan over all columns) under a POS
// account when expanded; shows key fields, status, and quick execute actions
export function POSDetailsPanel({ account, onExecute }: POSDetailsPanelProps) {
  return (
    <tr>
      <td colSpan={6} className="p-0">
        <div className="px-6 py-5" style={{ backgroundColor: "var(--input-bg)", borderTop: "1px solid var(--border)" }}>
          <div className="flex items-center gap-3 mb-4">
            <span className="text-[15px] font-display font-semibold" style={{ color: "var(--text)" }}>{account.posCode}</span>
            <POSStatusBadge status={account.status} />
            <span className="text-[13px]" style={{ color: "var(--text-muted)" }}>{account.region}</span>
          </div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">
            {fields.map(({ key, label, icon: Icon }) => (
              <div key={key} className="flex items-start gap-2.5">
                <div className="size-8 rounded-lg flex items-center justify-center shrink-0 mt-0.5" style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)" }}>
                  <Icon size={14} style={{ color: "var(--text-muted)" }} />
                </div>
                <div>
                  <p className="text-[11px] uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>{label}</p>
                  <p className="text-[13px] font-display font-medium" style={{ color: "var(--text)" }}>
                    {(account as unknown as Record<string, string>)[key] ?? "—"}
                  </p>
                </div>
              </div>
            ))}
          </div>
          {onExecute && (
            <div>
              <p className="text-[11px] uppercase tracking-wide mb-2" style={{ color: "var(--text-muted)" }}>Quick Actions</p>
              <div className="flex flex-wrap gap-2">
                {EXECUTE_ACTIONS.map((action) => {
                  const Icon = action.icon;
                  return (
                    <button
                      key={action.tab}
                      onClick={() => onExecute(action.tab, account.posCode)}
                      className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[12px] font-medium transition-all duration-200 cursor-pointer hover:opacity-80"
                      style={{ backgroundColor: `${action.color}15`, color: action.color }}
                    >
                      <Icon size={14} />
                      {action.label}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </td>
    </tr>
  );
}