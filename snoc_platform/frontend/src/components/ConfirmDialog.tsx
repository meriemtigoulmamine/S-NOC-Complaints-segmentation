// Reusable confirmation modal used before destructive actions (lock, delete,
// reset...). Renders a themed icon/buttons per `type` and supports closing
// via the backdrop, the X button, or the Escape key.
import { useEffect } from "react";
import { AlertTriangle, Info, X } from "lucide-react";

// Props: title/message text, button labels, visual type, and callbacks.
interface ConfirmDialogProps {
  title: string;
  message: string;
  confirmLabel: string;
  cancelLabel?: string;
  type?: "danger" | "warning" | "info" | "success";
  onConfirm: () => void;
  onCancel: () => void;
}

// Per-type styling: icon, icon badge colors, and confirm-button colors.
const TYPE_CONFIG = {
  danger: {
    icon: AlertTriangle,
    iconBg: "#FEE2E2",
    iconColor: "#DC2626",
    confirmBg: "#DC2626",
    confirmHover: "#B91C1C",
  },
  warning: {
    icon: AlertTriangle,
    iconBg: "#FEF3C7",
    iconColor: "#F59E0B",
    confirmBg: "#C18D39",
    confirmHover: "#A37628",
  },
  info: {
    icon: Info,
    iconBg: "#E6E8F5",
    iconColor: "#56483B",
    confirmBg: "#56483B",
    confirmHover: "#3D3229",
  },
  success: {
    icon: Info,
    iconBg: "#DCFCE7",
    iconColor: "#16A34A",
    confirmBg: "#16A34A",
    confirmHover: "#15803D",
  },
};

export function ConfirmDialog({
  title,
  message,
  confirmLabel,
  cancelLabel = "Cancel",
  type = "danger",
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const config = TYPE_CONFIG[type];
  const Icon = config.icon;

  // Close on Escape key; listener is removed when the component unmounts.
  useEffect(() => {
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
    };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [onCancel]);

  return (
    // Fixed overlay: a dimmed backdrop (click = cancel) over the dialog card.
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/50" onClick={onCancel} />
      {/* Dialog card with the close button and themed icon header. */}
      <div className="relative rounded-[13px] shadow-xl w-full max-w-[400px] overflow-hidden" style={{ backgroundColor: "var(--card)" }}>
        <button
          onClick={onCancel}
          className="absolute top-4 right-4 size-8 rounded-full flex items-center justify-center transition-colors cursor-pointer"
          style={{ color: "var(--text-muted)" }}
          onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = "var(--icon-bg)"; }}
          onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = "transparent"; }}
        >
          <X size={18} />
        </button>

        <div className="p-6">
          <div className="flex items-start gap-4">
            <div
              className="size-10 rounded-full flex items-center justify-center shrink-0"
              style={{ backgroundColor: config.iconBg }}
            >
              <Icon size={20} style={{ color: config.iconColor }} />
            </div>
            <div>
              <h3 className="text-[16px] font-semibold" style={{ color: "var(--text)" }}>{title}</h3>
              <p className="text-[14px] mt-1" style={{ color: "var(--text-muted)" }}>{message}</p>
            </div>
          </div>
        </div>

        <div className="flex items-center justify-end gap-3 px-6 py-4" style={{ borderTop: "1px solid var(--border)" }}>
          {/* Cancel button (bordered, neutral). */}
          <button
            onClick={onCancel}
            className="px-4 py-2 rounded-lg text-[14px] font-medium transition-colors cursor-pointer"
            style={{ color: "var(--text)", border: "1px solid var(--border)" }}
            onMouseEnter={(e) => e.currentTarget.style.backgroundColor = "var(--icon-bg)"}
            onMouseLeave={(e) => e.currentTarget.style.backgroundColor = "transparent"}
          >
            {cancelLabel}
          </button>
          {/* Confirm button (filled with the type's accent color). */}
          <button
            onClick={onConfirm}
            className="px-4 py-2 rounded-lg text-[14px] font-medium text-white transition-colors cursor-pointer"
            style={{ backgroundColor: config.confirmBg }}
            onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = config.confirmHover)}
            onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = config.confirmBg)}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}