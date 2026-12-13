// Skeleton loading placeholders shown while dashboard data is being fetched.
// Each exported skeleton mirrors the layout of the card it replaces so the
// transition to real content is seamless.

interface SkeletonProps {
  className?: string;
  style?: React.CSSProperties;
}

// Base building block: an animated pulse block with theme border color.
export function Skeleton({ className = "", style }: SkeletonProps) {
  return (
    <div
      className={`animate-pulse rounded ${className}`}
      style={{ backgroundColor: "var(--border)", ...style }}
    />
  );
}

// Placeholder for one KPI card (icon circle + text lines).
export function KpiCardSkeleton() {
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

// Placeholder for a donut/pie chart card with a legend.
export function ChartSkeleton() {
  return (
    <div className="rounded-2xl shadow-[0_6px_20px_-8px_rgba(58,77,233,0.15)] border p-5 flex-1 min-w-[300px]" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
      <Skeleton className="h-4 w-32 mb-4" />
      <div className="flex items-center gap-6">
        <Skeleton className="w-[150px] h-[150px] rounded-full" />
        <div className="grid grid-cols-2 gap-3 flex-1">
          {[...Array(6)].map((_, i) => (
            <div key={i} className="flex items-center gap-2">
              <Skeleton className="w-2 h-2 rounded-full" />
              <Skeleton className="h-3 w-16" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// Placeholder for a horizontal timeline/stage card.
export function TimelineSkeleton() {
  return (
    <div className="rounded-2xl shadow-[0_6px_20px_-8px_rgba(58,77,233,0.15)] border p-5 flex-1 min-w-[300px]" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
      <Skeleton className="h-4 w-36 mb-4" />
      <div className="flex flex-col gap-3">
        {[...Array(6)].map((_, i) => (
          <div key={i} className="flex items-center gap-3">
            <Skeleton className="h-3 w-20" />
            <Skeleton className="h-2.5 flex-1 rounded-full" />
            <Skeleton className="h-3 w-8" />
          </div>
        ))}
      </div>
    </div>
  );
}

// Placeholder for a vertical bar chart card.
export function BarChartSkeleton() {
  return (
    <div className="rounded-2xl shadow-[0_6px_20px_-8px_rgba(58,77,233,0.15)] border p-5 flex-1 min-w-[300px]" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
      <Skeleton className="h-4 w-32 mb-4" />
      <div className="h-[220px] flex items-end justify-around gap-4 px-4">
        {[...Array(4)].map((_, i) => (
          <Skeleton key={i} className="w-14 rounded-t" style={{ height: `${60 + Math.random() * 40}%` }} />
        ))}
      </div>
    </div>
  );
}

// Placeholder for the AI insights card (title, button, three tiles).
export function InsightsSkeleton() {
  return (
    <div className="rounded-2xl shadow-[0_6px_20px_-8px_rgba(58,77,233,0.15)] border p-5 flex-1 min-w-[320px]" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
      <div className="flex items-center justify-between mb-4">
        <Skeleton className="h-4 w-48" />
        <Skeleton className="h-8 w-36 rounded-md" />
      </div>
      <div className="grid grid-cols-3 gap-3">
        {[...Array(3)].map((_, i) => (
          <div key={i} className="rounded-xl p-3 flex flex-col gap-4" style={{ backgroundColor: "var(--border)" }}>
            <Skeleton className="w-9 h-9 rounded-full" />
            <div>
              <Skeleton className="h-5 w-16 mb-1" />
              <Skeleton className="h-3 w-24" />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// Placeholder for the recent activity table card.
export function TableSkeleton() {
  return (
    <div className="rounded-2xl shadow-[0_6px_20px_-8px_rgba(58,77,233,0.15)] border p-5 flex-1 min-w-[320px]" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
      <Skeleton className="h-4 w-28 mb-4" />
      <div className="flex flex-col gap-2">
        <div className="flex gap-4 pb-2">
          <Skeleton className="h-3 w-16" />
          <Skeleton className="h-3 w-24" />
          <Skeleton className="h-3 w-20" />
          <Skeleton className="h-3 w-16 ml-auto" />
        </div>
        {[...Array(5)].map((_, i) => (
          <div key={i} className="flex gap-4 py-2" style={{ borderTop: "1px solid var(--border)" }}>
            <Skeleton className="h-3 w-16" />
            <Skeleton className="h-3 w-28" />
            <Skeleton className="h-3 w-20" />
            <Skeleton className="h-3 w-14 ml-auto" />
          </div>
        ))}
      </div>
    </div>
  );
}