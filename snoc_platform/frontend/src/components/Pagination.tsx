// Reusable pagination control: prev/next buttons, a compact page-number
// window with ellipses for large page counts, and a "Showing X to Y of Z"
// summary. Renders nothing when there is a single page.
import { ChevronLeft, ChevronRight } from "lucide-react";

interface PaginationProps {
  currentPage: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  showing: number;
  total: number;
  perPage?: number;
}

export function Pagination({ currentPage, totalPages, onPageChange, showing, total, perPage = 7 }: PaginationProps) {
  // Single page means there is nothing to paginate.
  if (totalPages <= 1) return null;

  // Inclusive range of items currently displayed (1-based).
  const start = (currentPage - 1) * perPage + 1;
  const end = Math.min(currentPage * perPage, total);

  // Page window: first, last, neighbors of the current page, and "..." gaps.
  const getPageNumbers = (): (number | string)[] => {
    const pages: (number | string)[] = [];
    if (totalPages <= 7) {
      for (let i = 1; i <= totalPages; i++) pages.push(i);
    } else {
      pages.push(1);
      if (currentPage > 3) pages.push("...");
      for (let i = Math.max(2, currentPage - 1); i <= Math.min(totalPages - 1, currentPage + 1); i++) {
        pages.push(i);
      }
      if (currentPage < totalPages - 2) pages.push("...");
      pages.push(totalPages);
    }
    return pages;
  };

  return (
    <div className="flex items-center justify-center gap-6 mt-4">
      <p className="text-[13px] font-display" style={{ color: "var(--text-muted)" }}>
        Showing {start} to {end} of {total.toLocaleString()} results
      </p>
      <div className="flex items-center gap-1.5">
        {/* Previous-page button, disabled on the first page. */}
        <button
          onClick={() => onPageChange(Math.max(1, currentPage - 1))}
          disabled={currentPage === 1}
          className="size-8 rounded-md flex items-center justify-center transition-all duration-200 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
          style={{ border: "1px solid var(--border)", color: "var(--title)" }}
          onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
          onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
        >
          <ChevronLeft size={15} />
        </button>
        {getPageNumbers().map((p, i) =>
          p === "..." ? (
            <span key={`dots-${i}`} className="px-1 text-[13px]" style={{ color: "var(--text-muted)" }}>
              ...
            </span>
          ) : (
            <button
              key={p}
              onClick={() => onPageChange(p as number)}
              className={`size-8 rounded-md text-[13px] font-medium flex items-center justify-center transition-all duration-200 cursor-pointer`}
              style={
                p === currentPage
                  ? { backgroundColor: "#C60000", color: "#fff", border: "1px solid #C60000" }
                  : { border: "1px solid var(--border)", color: "var(--title)" }
              }
              onMouseEnter={(e) => { if (p !== currentPage) e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
              onMouseLeave={(e) => { if (p !== currentPage) e.currentTarget.style.backgroundColor = "transparent"; }}
            >
              {p}
            </button>
          )
        )}
        {/* Next-page button, disabled on the last page. */}
        <button
          onClick={() => onPageChange(Math.min(totalPages, currentPage + 1))}
          disabled={currentPage === totalPages}
          className="size-8 rounded-md flex items-center justify-center transition-all duration-200 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
          style={{ border: "1px solid var(--border)", color: "var(--title)" }}
          onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
          onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
        >
          <ChevronRight size={15} />
        </button>
      </div>
    </div>
  );
}
