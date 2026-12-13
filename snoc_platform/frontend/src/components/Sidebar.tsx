// Left navigation sidebar: brand logo, role-filtered nav items, a dark/light
// theme toggle, and the current user with a logout button. On mobile it is a
// slide-in drawer controlled by the `open` prop with a backdrop overlay.
import { LayoutDashboard, Mail, ScanFace, ClipboardList, ShieldAlert, Grid3x3, Activity, GitBranch, FileText, Settings, MessageCircle, Moon, Sun, LogOut } from 'lucide-react';
import { useNavigate, useLocation } from 'react-router-dom';
import logo from '../assets/logo.png';
import { useAuth } from '../context/AuthContext';

// Brand/theme colors used by the sidebar styling.
const COLORS = {
  brand: "#C60000",
  sidebarText: "#E6E8F5",
  sidebarActiveBg: "#E6E8F5",
  sidebarActiveText: "#060923",
};

// Every navigation item; filtered below by the user's role.
const ALL_NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "email", label: "Email Requests", icon: Mail },
  { id: "pos", label: "POS Accounts", icon: ScanFace },
  { id: "snoc-logs", label: "SNOC Logs", icon: ClipboardList },
  { id: "escalations", label: "Escalations", icon: ShieldAlert },
  { id: "execute", label: "Exécuter", icon: Grid3x3 },
  { id: "analytics", label: "Analytics", icon: Activity },
  { id: "workflow", label: "Workflow Monitor", icon: GitBranch },
  { id: "chatbot", label: "Chatbot", icon: MessageCircle },
  { id: "logs", label: "System Logs", icon: FileText },
  { id: "settings", label: "Settings", icon: Settings },
];

// Pages accessible per role: admins get everything, animateurs only execute.
const ADMIN_IDS = ["dashboard", "email", "pos", "snoc-logs", "escalations", "execute", "analytics", "workflow", "chatbot", "logs", "settings"];
const ANIMATEUR_IDS = ["execute"];

interface SidebarProps {
  dark: boolean;
  setDark: (value: boolean) => void;
  role: string;
  open: boolean;
  onClose: () => void;
}

export function Sidebar({ dark, setDark, role, open, onClose }: SidebarProps) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  // Keep only the nav items allowed for the current role.
  const allowedIds = role === 'admin' ? ADMIN_IDS : ANIMATEUR_IDS;
  const navItems = ALL_NAV_ITEMS.filter(item => allowedIds.includes(item.id));
  // Active page derived from the current route segment.
  const active = location.pathname.slice(1) || "dashboard";

  return (
    <>
      {/* Mobile-only backdrop that closes the drawer when clicked. */}
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden bg-black/40" onClick={onClose} />
      )}
      {/* Drawer on mobile, sticky panel on desktop (lg+). */}
      <aside
      className={`fixed inset-y-0 left-0 z-50 flex flex-col w-[266px] shrink-0 h-screen overflow-y-auto transition-transform duration-300 lg:sticky lg:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}
      style={{ backgroundColor: "var(--sidebar-bg)" }}
    >
      <div>
        <div className="px-[27px] pt-[24px] pb-[16px] flex justify-center">
          <img src={logo} alt="SNOC by Djezzy" className="h-[85px] object-contain" />
        </div>
        <div className="mx-[31px]" style={{ borderBottom: "1px solid var(--sidebar-text)", opacity: 0.2 }} />

      {/* Navigation list; the active item gets highlighted styling. */}
        <nav className="flex flex-col gap-[6px] px-[31px] mt-[20px]">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = active === item.id;
            return (
              <button
                key={item.id}
                onClick={() => { navigate("/" + item.id); onClose(); }}
                className="flex items-center gap-[14px] px-[12px] py-[9px] rounded-lg text-[12px] font-medium transition-all duration-200 text-left cursor-pointer hover:opacity-90"
                style={{
                  backgroundColor: isActive ? "var(--sidebar-active-bg)" : "transparent",
                  color: isActive ? "var(--sidebar-active-text)" : "var(--sidebar-text)",
                }}
              >
                <Icon size={19} strokeWidth={1.8} />
                <span className="flex-1">{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      {/* Footer: dark/light toggle and the user block with logout. */}
      <div className="px-[31px] pb-[24px] flex flex-col gap-[16px] pt-[16px]">
        <div className="flex gap-[6px] p-[3px] rounded-lg w-full" style={{ backgroundColor: "var(--input-bg)" }}>
          <button
            onClick={() => setDark(true)}
            className="flex-1 flex items-center justify-center gap-1.5 px-3 py-[6px] rounded-md text-[11px] font-medium cursor-pointer transition-colors duration-200"
            style={{
              backgroundColor: dark ? "var(--card)" : "transparent",
              color: dark ? "var(--text)" : "var(--text-muted)",
            }}
          >
            <Moon size={13} /> Dark
          </button>
          <button
            onClick={() => setDark(false)}
            className="flex-1 flex items-center justify-center gap-1.5 px-3 py-[6px] rounded-md text-[11px] font-medium cursor-pointer transition-colors duration-200"
            style={{
              backgroundColor: !dark ? "var(--card)" : "transparent",
              color: !dark ? "var(--text)" : "var(--text-muted)",
            }}
          >
            <Sun size={13} /> Light
          </button>
        </div>

        <div
          className="flex items-center gap-2 pt-2 cursor-pointer hover:opacity-80 transition-opacity duration-200"
          onClick={logout}
        >
          <div className="w-[36px] h-[36px] rounded-full bg-white flex items-center justify-center">
            <span className="text-sm font-medium" style={{ color: COLORS.brand }}>
              {user?.name?.charAt(0) || 'U'}
            </span>
          </div>
          <div className="flex flex-col leading-tight flex-1 min-w-0">
            <p className="text-[13px] font-medium text-[#F6F8FA] truncate">{user?.name || 'User'}</p>
            <p className="text-[10px] text-[#F6F8FA]/70 capitalize">{user?.role || ''}</p>
          </div>
          <LogOut size={16} className="shrink-0" style={{ color: "var(--sidebar-text)", opacity: 0.8 }} />
        </div>
      </div>
    </aside>
    </>
  );
}