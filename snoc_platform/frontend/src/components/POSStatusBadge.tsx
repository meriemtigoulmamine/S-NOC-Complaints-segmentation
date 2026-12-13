// Small pill badge showing a POS account's lock state (unlocked/locked)
// with a colored dot. Unknown statuses fall back to the locked styling.
const STYLES = {
  unlocked: { bg: "var(--badge-unlocked-bg)", dot: "var(--badge-unlocked-dot)", text: "var(--badge-unlocked-text)" },
  locked: { bg: "var(--badge-locked-bg)", dot: "var(--badge-locked-dot)", text: "var(--badge-locked-text)" },
};

export function POSStatusBadge({ status }: { status: string }) {
  // Resolve styling; default to locked for unrecognized status values.
  const s = STYLES[status as keyof typeof STYLES] || STYLES.locked;
  // Capitalize the status for display ("locked" -> "Locked").
  const label = status.charAt(0).toUpperCase() + status.slice(1);
  return (
    <span
      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[12px] font-medium"
      style={{ backgroundColor: s.bg, color: s.text }}
    >
      <span className="size-1.5 rounded-full" style={{ backgroundColor: s.dot }} />
      {label}
    </span>
  );
}