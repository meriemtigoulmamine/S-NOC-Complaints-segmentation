import { useMemo, useState, useEffect } from "react";
import { Users, ShieldCheck, Lock, ArrowUpRight, ArrowDownRight } from "lucide-react";
import { POSFilters } from "./POSFilters";
import { POSAccountsTable } from "./POSAccountsTable";
import { POSHistoryModal } from "./POSHistoryModal";
import { ConfirmDialog } from "./ConfirmDialog";
import { Toast } from "./Toast";
import { Pagination } from "./Pagination";
import { Skeleton } from "./Skeleton";
import { accountsApi } from "../api/accounts";
import { useAutoRefresh } from "../context/AutoRefreshContext";
import type { Account, POSDisplayAccount, AccountStats } from "../types";

// Maps the backend Account to the display model used by the table and details panel
function mapAccount(a: Account): POSDisplayAccount {
  return {
    id: a.id,
    posCode: a.pos_code,
    posName: a.pos_name,
    status: (a.status === "locked" ? "locked" : "unlocked") as "locked" | "unlocked",
    region: a.region,
    owner: a.owner,
    complaints: a.complaint_count,
  };
}

function StatCardSkeleton() {
  return (
    <div className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-4 flex items-center gap-4 flex-1 min-w-[220px]" style={{ backgroundColor: "var(--card)" }}>
      <Skeleton className="w-[55px] h-[55px] rounded-full" />
      <div className="flex flex-col gap-2 flex-1">
        <Skeleton className="h-3 w-20" />
        <Skeleton className="h-7 w-16" />
        <Skeleton className="h-2.5 w-24" />
      </div>
    </div>
  );
}

function FilterBarSkeleton() {
  return (
    <div className="rounded-[13px] shadow p-4 flex flex-wrap items-end gap-4" style={{ backgroundColor: "var(--card)" }}>
      <div className="flex-1 min-w-[240px]">
        <Skeleton className="h-10 w-full rounded-lg" />
      </div>
      <div>
        <Skeleton className="h-3 w-12 mb-1.5" />
        <Skeleton className="h-10 w-28 rounded-lg" />
      </div>
      <div>
        <Skeleton className="h-3 w-12 mb-1.5" />
        <Skeleton className="h-10 w-32 rounded-lg" />
      </div>
      <div>
        <Skeleton className="h-3 w-12 mb-1.5" />
        <Skeleton className="h-10 w-36 rounded-lg" />
      </div>
      <Skeleton className="h-10 w-32 rounded-lg" />
    </div>
  );
}

function TableSkeleton() {
  return (
    <div className="rounded-[13px] shadow overflow-hidden" style={{ backgroundColor: "var(--card)" }}>
      <div className="px-5 py-4 flex items-center justify-between" style={{ borderBottom: "1px solid var(--border)" }}>
        <Skeleton className="h-4 w-32" />
        <Skeleton className="h-3 w-48" />
      </div>
      <table className="w-full text-left">
        <thead>
          <tr className="border-b border-black/5">
            {["POS Code", "Status", "Region", "Owner", "Complaints", "Actions"].map((c) => (
              <th key={c} className="px-5 py-3">
                <Skeleton className="h-3 w-16" />
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {[...Array(7)].map((_, i) => (
            <tr key={i} className="border-b border-black/5 last:border-0">
              <td className="px-5 py-4"><Skeleton className="h-4 w-20" /></td>
              <td className="px-5 py-4"><Skeleton className="h-6 w-16 rounded-full" /></td>
              <td className="px-5 py-4"><Skeleton className="h-4 w-20" /></td>
              <td className="px-5 py-4"><Skeleton className="h-4 w-20" /></td>
              <td className="px-5 py-4"><Skeleton className="h-4 w-16" /></td>
              <td className="px-5 py-4">
                <div className="flex items-center gap-2">
                  <Skeleton className="h-8 w-24 rounded-md" />
                  <Skeleton className="h-8 w-8 rounded-md" />
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function PaginationSkeleton() {
  return (
    <div className="flex items-center justify-between mt-4">
      <Skeleton className="h-4 w-48" />
      <div className="flex items-center gap-1.5">
        <Skeleton className="h-8 w-8 rounded-md" />
        {[...Array(5)].map((_, i) => (
          <Skeleton key={i} className="h-8 w-8 rounded-md" />
        ))}
        <Skeleton className="h-8 w-8 rounded-md" />
      </div>
    </div>
  );
}

// POS accounts page: stats cards, filters, sortable table with expandable details,
// operation-history modal, lock/unlock with confirmation dialog, and CSV export
export function POSAccountsPage({ onNavigate }: { onNavigate?: (id: string, params?: { tab?: string; posCode?: string }) => void }) {
  // Page state: account list + stats, filter values, pagination, selected POS for the
  // history modal, sort config, lock/unlock confirmation, and toast feedback
  const [loading, setLoading] = useState(true);
  const [accounts, setAccounts] = useState<POSDisplayAccount[]>([]);
  const [stats, setStats] = useState<AccountStats | null>(null);
  const [regions] = useState<string[]>(["EST", "OUEST", "NORD", "SUD"]);
  const [filters, setFilters] = useState({
    search: "",
    status: "all",
    region: "all",
    sortBy: "posCode",
  });
  const [page, setPage] = useState(1);
  const [selectedPOS, setSelectedPOS] = useState<string | null>(null);
  const [sortConfig, setSortConfig] = useState<{ key: string; direction: "asc" | "desc" }>({ key: "posCode", direction: "asc" });
  const [confirmDialog, setConfirmDialog] = useState<{ account: POSDisplayAccount; action: "lock" | "unlock" } | null>(null);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);
  const { autoRefresh } = useAutoRefresh();

  // Loads accounts and stats in parallel from the backend API
  const fetchAccounts = () => {
    return Promise.all([accountsApi.getAll(), accountsApi.getStats()])
      .then(([accts, st]) => {
        setAccounts(accts.map(mapAccount));
        setStats(st);
      })
      .catch(console.error);
  };

  useEffect(() => {
    fetchAccounts().finally(() => setLoading(false));
  }, []);

  // Poll every 15 seconds while auto-refresh is enabled (from AutoRefreshContext)
  useEffect(() => {
    if (!autoRefresh) return;
    const interval = setInterval(fetchAccounts, 15000);
    return () => clearInterval(interval);
  }, [autoRefresh]);

  // Summary stat cards from the API stats payload
  const statCards = useMemo(() => {
    const s = stats || { total: 0, unlocked: 0, locked: 0 };
    return [
      { label: "Total POS Accounts", value: s.total.toLocaleString(), icon: Users, delta: "", up: true },
      { label: "Unlocked Accounts", value: s.unlocked.toLocaleString(), icon: ShieldCheck, delta: "", up: true },
      { label: "Locked Accounts", value: s.locked.toString(), icon: Lock, delta: "", up: true },
    ];
  }, [stats]);

  const handleSort = (key: string) => {
    setSortConfig((prev) => ({
      key,
      direction: prev.key === key && prev.direction === "asc" ? "desc" : "asc",
    }));
  };

  // Lock/unlock: compute the inverse action and open the confirmation dialog
  const handleToggleStatus = (account: POSDisplayAccount) => {
    const action = account.status === "unlocked" ? "lock" : "unlock";
    setConfirmDialog({ account, action });
  };

  // Confirmed action: call the lock/unlock API, update the row optimistically, show toast
  const confirmToggleStatus = () => {
    if (!confirmDialog) return;
    const { account, action } = confirmDialog;
    const endpoint = action === "lock"
      ? accountsApi.lock(account.posCode)
      : accountsApi.unlock(account.posCode);

    endpoint
      .then(() => {
        setAccounts((prev) =>
          prev.map((a) =>
            a.id === account.id
              ? { ...a, status: action === "lock" ? "locked" : "unlocked" }
              : a
          )
        );
        setConfirmDialog(null);
        setToast({ message: `Account ${account.posCode} ${action === "lock" ? "Locked" : "Unlocked"}`, type: "success" });
      })
      .catch(() => {
        setToast({ message: `Failed to ${action} account ${account.posCode}`, type: "error" });
      });
  };

  // Client-side search/status/region filtering + column sorting
  const filtered = useMemo(() => {
    let result = accounts.filter((acc) => {
      const matchesSearch =
        !filters.search ||
        acc.posCode.includes(filters.search) ||
        acc.owner.toLowerCase().includes(filters.search.toLowerCase());
      const matchesStatus = filters.status === "all" || acc.status === filters.status;
      const matchesRegion = filters.region === "all" || (acc.region || "").toUpperCase() === filters.region.toUpperCase();
      return matchesSearch && matchesStatus && matchesRegion;
    });

    result.sort((a, b) => {
      let comparison = 0;
      switch (sortConfig.key) {
        case "posCode":
          comparison = a.posCode.localeCompare(b.posCode);
          break;
        case "status":
          comparison = a.status.localeCompare(b.status);
          break;
        case "region":
          comparison = a.region.localeCompare(b.region);
          break;
        case "owner":
          comparison = a.owner.localeCompare(b.owner);
          break;
        case "complaints":
          comparison = a.complaints - b.complaints;
          break;
        default:
          comparison = 0;
      }
      return sortConfig.direction === "asc" ? comparison : -comparison;
    });

    return result;
  }, [accounts, filters, sortConfig]);

  // CSV export of the currently filtered rows
  function handleExportCsv() {
    const header = "POS Code,Status,Region,Owner,Complaints\n";
    const rows = filtered
      .map((a) => `${a.posCode},${a.status},${a.region},${a.owner},${a.complaints}`)
      .join("\n");
    const blob = new Blob([header + rows], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "pos-accounts.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

  // Selected account lookup for the history modal. Pagination total comes from stats.total
  const selectedAccount = accounts.find((a) => a.posCode === selectedPOS);
  const totalCount = stats?.total || 0;
  const perPage = 7;

  return (
    <div>
      <div className="flex flex-col gap-6 max-w-[1300px]">
        {loading ? (
          <>
            <div className="flex flex-wrap gap-4">
              {[...Array(4)].map((_, i) => (
                <StatCardSkeleton key={i} />
              ))}
            </div>
            <FilterBarSkeleton />
            <TableSkeleton />
            <PaginationSkeleton />
          </>
        ) : (
          <>
            <div className="flex flex-wrap gap-4">
              {statCards.map((k) => {
                const Icon = k.icon;
                return (
                  <div
                    key={k.label}
                    className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-4 flex items-center gap-4 flex-1 min-w-[220px] cursor-pointer transition-all duration-200 hover:shadow-[0_8px_20px_-4px_rgba(0,0,0,0.15)] hover:scale-[1.02]"
                    style={{ backgroundColor: "var(--card)" }}
                  >
                    <div className="w-[55px] h-[55px] rounded-full flex items-center justify-center shrink-0" style={{ backgroundColor: "var(--icon-bg)" }}>
                      <Icon size={24} color="#56483B" strokeWidth={1.8} />
                    </div>
                    <div className="flex flex-col gap-1">
                      <p className="text-[13px]" style={{ color: "var(--text-muted)" }}>{k.label}</p>
                      <p className="text-[28px] font-semibold leading-none" style={{ color: "var(--text)" }}>{k.value}</p>
                      {k.delta && (
                        <div className="flex items-center gap-1 text-[11px] font-medium">
                          <span style={{ color: k.up ? "#00AC4F" : "#D0004B" }}>{k.delta}</span>
                          {k.up ? (
                            <ArrowUpRight size={13} color="#00AC4F" />
                          ) : (
                            <ArrowDownRight size={13} color="#D0004B" />
                          )}
                          <span style={{ color: "var(--text-muted)" }}>this month</span>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            <POSFilters
              search={filters.search}
              onSearchChange={(s) => setFilters({ ...filters, search: s })}
              statusFilter={filters.status}
              onStatusChange={(s) => { setFilters({ ...filters, status: s }); setPage(1); }}
              regionFilter={filters.region}
              onRegionChange={(r) => { setFilters({ ...filters, region: r }); setPage(1); }}
              sortBy={filters.sortBy}
              onSortChange={(s) => { setSortConfig({ key: s, direction: "asc" }); setFilters({ ...filters, sortBy: s }); }}
              onExport={handleExportCsv}
              regions={regions}
            />

            <POSAccountsTable accounts={filtered.slice((page - 1) * perPage, page * perPage)} onViewHistory={setSelectedPOS} onToggleStatus={handleToggleStatus} sortConfig={sortConfig} onSort={handleSort} onClearFilters={() => setFilters({ search: "", status: "all", region: "all", sortBy: "posCode" })} onExecute={(tab, posCode) => onNavigate?.("execute", { tab, posCode })} />

            <Pagination
              currentPage={page}
              totalPages={Math.ceil(totalCount / perPage)}
              onPageChange={setPage}
              showing={filtered.length}
              total={totalCount}
            />
          </>
        )}
      </div>

      {/* History modal for the selected POS account */}
      {selectedAccount && (
        <POSHistoryModal
          account={{
            id: selectedAccount.id,
            pos_code: selectedAccount.posCode,
            pos_name: selectedAccount.posName,
            region: selectedAccount.region,
            status: selectedAccount.status,
            last_active: "",
            complaint_count: selectedAccount.complaints,
            owner: selectedAccount.owner,
          }}
          onClose={() => setSelectedPOS(null)}
        />
      )}

      {/* Lock/unlock confirmation dialog */}
      {confirmDialog && (
        <ConfirmDialog
          title={confirmDialog.action === "lock" ? "Lock Account" : "Unlock Account"}
          message={
            confirmDialog.action === "lock"
              ? `Are you sure you want to lock account ${confirmDialog.account.posCode}?`
              : `Are you sure you want to unlock account ${confirmDialog.account.posCode}?`
          }
          confirmLabel={confirmDialog.action === "lock" ? "Lock" : "Unlock"}
          type={confirmDialog.action === "lock" ? "danger" : "success"}
          onConfirm={confirmToggleStatus}
          onCancel={() => setConfirmDialog(null)}
        />
      )}

      {/* Toast feedback after lock/unlock attempts */}
      {toast && (
        <Toast
          message={toast.message}
          type={toast.type}
          onClose={() => setToast(null)}
        />
      )}
    </div>
  );
}
