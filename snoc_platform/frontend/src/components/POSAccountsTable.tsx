import { useState } from "react";
import { History, ChevronUp, ChevronDown, Lock, Unlock, SearchX, FileText } from "lucide-react";
import { POSStatusBadge } from "./POSStatusBadge";
import { POSDetailsPanel } from "./POSDetailsPanel";
import type { POSDisplayAccount } from "../types";

interface POSAccountsTableProps {
  accounts: POSDisplayAccount[];
  onViewHistory: (posCode: string) => void;
  onToggleStatus: (account: POSDisplayAccount) => void;
  sortConfig: { key: string; direction: "asc" | "desc" };
  onSort: (key: string) => void;
  onClearFilters: () => void;
  onExecute?: (tab: string, posCode: string) => void;
}

// Complaint count color scale: <=1 green, <=4 amber, >4 red
function complaintsColor(n: number): string {
  if (n <= 1) return "text-[#00AC4F]";
  if (n <= 4) return "text-[#C18D39]";
  return "text-[#FF383C]";
}

interface Column {
  key: string;
  label: string;
  sortable?: boolean;
}

const COLUMNS: Column[] = [
  { key: "posCode", label: "POS Code", sortable: true },
  { key: "status", label: "Status", sortable: true },
  { key: "region", label: "Region", sortable: true },
  { key: "owner", label: "Owner", sortable: true },
  { key: "complaints", label: "Complaints", sortable: true },
  { key: "actions", label: "Actions", sortable: false },
];

function SortIcon({ column, sortConfig }: { column: string; sortConfig: { key: string; direction: "asc" | "desc" } }) {
  if (sortConfig.key !== column) {
    return (
      <span className="ml-1" style={{ color: "var(--text-muted)" }}>
        <ChevronUp size={12} className="opacity-50" />
      </span>
    );
  }
  return (
    <span className="ml-1" style={{ color: "var(--title)" }}>
      {sortConfig.direction === "asc" ? (
        <ChevronUp size={12} />
      ) : (
        <ChevronDown size={12} />
      )}
    </span>
  );
}

// Sortable accounts table with expandable detail rows and per-row actions (history,
// details, lock/unlock). "Execute" actions jump to the execute page via onExecute
export function POSAccountsTable({ accounts, onViewHistory, onToggleStatus, sortConfig, onSort, onClearFilters, onExecute }: POSAccountsTableProps) {
  const [expandedId, setExpandedId] = useState<string | null>(null);

  // Which row's detail panel is expanded (at most one at a time)
  const toggleExpand = (id: string) => {
    setExpandedId((prev) => (prev === id ? null : id));
  };

  return (
    <div className="rounded-[13px] shadow overflow-hidden" style={{ backgroundColor: "var(--card)" }}>
      {accounts.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 px-4">
          <div className="size-12 rounded-full flex items-center justify-center mb-4" style={{ backgroundColor: "var(--icon-bg)" }}>
            <SearchX size={22} style={{ color: "var(--text-muted)" }} />
          </div>
          <p className="text-[15px] font-display font-semibold" style={{ color: "var(--text)" }}>No accounts match your filters</p>
          <p className="text-[13px] mt-1" style={{ color: "var(--text-muted)" }}>Try adjusting your search or filter criteria</p>
          <button
            onClick={onClearFilters}
            className="mt-4 px-4 py-2 rounded-lg text-[13px] font-display font-medium transition-colors cursor-pointer"
            style={{ border: "1px solid var(--border)", color: "var(--title)" }}
            onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
            onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
          >
            Clear all filters
          </button>
        </div>
      ) : (
        <table className="w-full text-left">
          <thead>
            <tr style={{ borderBottom: "1px solid var(--border)" }}>
              {COLUMNS.map((col) => (
                <th
                  key={col.key}
                  className={`px-5 py-3 text-[13px] font-display font-medium transition-colors duration-150 ${col.sortable ? "cursor-pointer select-none" : ""}`}
                  style={{ color: "var(--text)" }}
                  onClick={() => col.sortable && onSort(col.key)}
                >
                  <div className="flex items-center">
                    {col.label}
                    {col.sortable && <SortIcon column={col.key} sortConfig={sortConfig} />}
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {accounts.map((acc) => (
              <>
                <tr
                  key={acc.id}
                  className="transition-colors duration-150 cursor-pointer"
                  style={{ borderBottom: "1px solid var(--border)" }}
                  onClick={() => toggleExpand(acc.id)}
                  onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--input-bg)"; }}
                  onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = expandedId === acc.id ? "var(--input-bg)" : "transparent"; }}
                >
                  <td className="px-5 py-4">
                    <span className="text-[14px] font-display font-medium" style={{ color: "var(--text)" }}>{acc.posCode}</span>
                  </td>
                  <td className="px-5 py-4">
                    <POSStatusBadge status={acc.status} />
                  </td>
                  <td className="px-5 py-4 text-[14px] font-display" style={{ color: "var(--text)" }}>{acc.region}</td>
                  <td className="px-5 py-4 text-[14px] font-display" style={{ color: "var(--text)" }}>{acc.owner}</td>
                  <td className={`px-5 py-4 text-[14px] font-display font-semibold ${complaintsColor(acc.complaints)}`}>
                    {acc.complaints}
                  </td>
                  <td className="px-5 py-4">
                    <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
                      <button
                        onClick={() => onViewHistory(acc.posCode)}
                        className="flex items-center gap-1.5 rounded-md px-3 py-1.5 text-[13px] font-display font-medium transition-all duration-200 cursor-pointer"
                        style={{ border: "1px solid var(--border)", color: "var(--title)" }}
                        onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
                        onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
                      >
                        <History size={13} />
                        View History
                      </button>
                      <button
                        onClick={(e) => { e.stopPropagation(); toggleExpand(acc.id); }}
                        className="flex items-center gap-1.5 rounded-md px-3 py-1.5 text-[13px] font-display font-medium transition-all duration-200 cursor-pointer"
                        style={{
                          border: "1px solid var(--border)",
                          color: "var(--title)",
                          backgroundColor: expandedId === acc.id ? "var(--icon-bg)" : "transparent",
                        }}
                        onMouseEnter={(e) => { if (expandedId !== acc.id) e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
                        onMouseLeave={(e) => { if (expandedId !== acc.id) e.currentTarget.style.backgroundColor = "transparent"; }}
                      >
                        <FileText size={13} />
                        Details
                      </button>
                      <button
                        onClick={() => onToggleStatus(acc)}
                        className="flex items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-[13px] font-display font-medium transition-all duration-200 cursor-pointer min-w-[90px]"
                        style={{
                          border: `1px solid ${acc.status === "locked" ? "#16A34A" : "#DC2626"}`,
                          color: acc.status === "locked" ? "#16A34A" : "#DC2626",
                        }}
                        onMouseEnter={(e) => {
                          e.currentTarget.style.backgroundColor = acc.status === "locked" ? "#DCFCE7" : "#FEE2E2";
                        }}
                        onMouseLeave={(e) => {
                          e.currentTarget.style.backgroundColor = "transparent";
                        }}
                      >
                        {acc.status === "locked" ? (
                          <>
                            <Unlock size={13} />
                            Unlock
                          </>
                        ) : (
                          <>
                            <Lock size={13} />
                            Lock
                          </>
                        )}
                      </button>
                    </div>
                  </td>
                </tr>
                {/* Expandable details panel rendered as an extra full-width row */}
                {expandedId === acc.id && <POSDetailsPanel key={`detail-${acc.id}`} account={acc as any} onExecute={onExecute} />}
              </>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}