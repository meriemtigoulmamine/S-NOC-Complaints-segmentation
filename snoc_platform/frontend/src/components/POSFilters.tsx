import { Search, Download } from "lucide-react";

interface POSFiltersProps {
  search: string;
  onSearchChange: (value: string) => void;
  statusFilter: string;
  onStatusChange: (value: string) => void;
  regionFilter: string;
  onRegionChange: (value: string) => void;
  sortBy: string;
  onSortChange: (value: string) => void;
  onExport: () => void;
  regions?: string[];
}

// Controlled filter bar for the POS table: search text, status, region, sort key, and
// the CSV export trigger. All state lives in POSAccountsPage; this component only
// forwards changes through callbacks
export function POSFilters({
  search,
  onSearchChange,
  statusFilter,
  onStatusChange,
  regionFilter,
  onRegionChange,
  sortBy,
  onSortChange,
  onExport,
  regions = [],
}: POSFiltersProps) {
  return (
    <div className="rounded-[13px] shadow p-4 flex flex-wrap items-end gap-4" style={{ backgroundColor: "var(--card)" }}>
      <div className="flex-1 min-w-[240px]">
        <div className="flex items-center gap-2 rounded-lg px-5 py-2.5 w-full" style={{ backgroundColor: "var(--input-bg)" }}>
          <Search size={16} style={{ color: "var(--text-muted)" }} />
          <input
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search POS"
            className="bg-transparent outline-none text-[13px] w-full"
            style={{ color: "var(--text)" }}
          />
        </div>
      </div>

      <div>
        <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>Status</label>
        <select
          value={statusFilter}
          onChange={(e) => onStatusChange(e.target.value)}
          className="rounded-lg px-5 py-2.5 text-[14px] font-display outline-none transition-all duration-200 cursor-pointer"
          style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
        >
          <option value="all">All Status</option>
          <option value="unlocked">Unlocked</option>
          <option value="locked">Locked</option>
        </select>
      </div>

      <div>
        <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>Region</label>
        <select
          value={regionFilter}
          onChange={(e) => onRegionChange(e.target.value)}
          className="rounded-lg px-5 py-2.5 text-[14px] font-display outline-none transition-all duration-200 cursor-pointer"
          style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
        >
          <option value="all">All Regions</option>
          {regions.map((r) => (
            <option key={r} value={r}>{r}</option>
          ))}
        </select>
      </div>

      <div>
        <label className="block text-[12px] mb-1 font-display" style={{ color: "var(--text)" }}>Sort By</label>
        <select
          value={sortBy}
          onChange={(e) => onSortChange(e.target.value)}
          className="rounded-lg px-5 py-2.5 text-[14px] font-display outline-none transition-all duration-200 cursor-pointer"
          style={{ border: "1px solid var(--border)", color: "var(--text)", backgroundColor: "var(--input-bg)" }}
        >
          <option value="complaints">Complaints</option>
          <option value="posCode">POS Code</option>
          <option value="owner">Owner</option>
        </select>
      </div>

      <button
        onClick={onExport}
        className="flex items-center gap-2 rounded-lg px-5 py-2.5 text-[14px] font-display font-medium transition-all duration-200 cursor-pointer"
        style={{ border: "1px solid var(--title)", color: "var(--title)" }}
        onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
        onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
      >
        <Download size={15} />
        Export CSV
      </button>
    </div>
  );
}