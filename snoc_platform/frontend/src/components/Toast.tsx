// Transient toast notification (success/error) shown in the bottom-right
// corner; auto-dismisses after 4 seconds or closes via the X button.
import { useEffect } from "react";
import { CheckCircle, XCircle, X } from "lucide-react";

interface ToastProps {
  message: string;
  type: "success" | "error";
  onClose: () => void;
}

// Per-type styling: icon plus theme-variable colors for bg/border/icon/text.
const TYPE_CONFIG = {
  success: {
    icon: CheckCircle,
    bg: "var(--toast-success-bg)",
    border: "var(--toast-success-border)",
    iconColor: "var(--toast-success-icon)",
    text: "var(--toast-success-text)",
  },
  error: {
    icon: XCircle,
    bg: "var(--toast-error-bg)",
    border: "var(--toast-error-border)",
    iconColor: "var(--toast-error-icon)",
    text: "var(--toast-error-text)",
  },
};

export function Toast({ message, type, onClose }: ToastProps) {
  const config = TYPE_CONFIG[type];
  const Icon = config.icon;

  // Auto-dismiss after 4 seconds; cleared if the toast unmounts earlier.
  useEffect(() => {
    const timer = setTimeout(onClose, 4000);
    return () => clearTimeout(timer);
  }, [onClose]);

  return (
    <div className="fixed bottom-6 right-6 z-50 animate-slide-up">
      <div
        className="flex items-center gap-3 px-4 py-3 rounded-xl shadow-lg border"
        style={{ backgroundColor: config.bg, borderColor: config.border }}
      >
        <Icon size={20} style={{ color: config.iconColor }} />
        <p className="text-[14px] font-medium" style={{ color: config.text }}>{message}</p>
        <button
          onClick={onClose}
          className="ml-2 size-6 rounded-full flex items-center justify-center transition-colors cursor-pointer"
          style={{ color: config.text }}
          onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = `${config.iconColor}20`)}
          onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = "transparent")}
        >
          <X size={14} />
        </button>
      </div>
    </div>
  );
}