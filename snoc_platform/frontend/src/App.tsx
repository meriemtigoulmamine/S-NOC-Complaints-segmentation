// Root application: defines React Router routes, wraps the app in the auth /
// theme / auto-refresh / chat providers, and renders the main dashboard layout.
import { useState, useEffect, useCallback, useRef } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ThemeProvider, useTheme } from './context/ThemeContext';
import { AutoRefreshProvider } from './context/AutoRefreshContext';
import { ChatProvider, useChat } from './context/ChatContext';
import { apiClient } from './api/client';
import { Sidebar } from './components/Sidebar';
import { Topbar } from './components/Topbar';
import { DashboardPage } from './components/DashboardPage';
import { POSAccountsPage } from './components/POSAccountsPage';
import { EmailRequestsPage } from './components/EmailRequestsPage';
import SnocLogsPage from './components/SnocLogs';
import SystemLogsPage from './components/SystemLogs';
import AnalyticsPage from './components/Analytics';
import { EscalationsPage } from './components/EscalationsPage';
import { ExecuteOperationsPage } from './components/ExecuteOperationsPage';
import { LoginPage } from './components/LoginPage';
import { SettingsPage } from './components/SettingsPage';
import WorkFlowMonitor from './components/WorkFlowMonitor';
import { ChatPanel } from './components/ChatPanel';
import ChatPage from './components/ChatPage';

// Title/subtitle shown in the top bar for every route segment.
const PAGE_META: Record<string, { title: string; subtitle: string }> = {
  dashboard: { title: "Dashboard", subtitle: "Updated in real time" },
  email: { title: "Email Requests", subtitle: "Inbound support emails processed by the AI pipeline" },
  pos: { title: "POS Accounts", subtitle: "Manage merchant terminal accounts" },
  "snoc-logs": { title: "SNOC Logs", subtitle: "Full traceability of every AI and agent action" },
  escalations: { title: "Escalations", subtitle: "Requests waiting on a human decision" },
  execute: { title: "Exécuter", subtitle: "Effectuer une opération manuelle" },
  analytics: { title: "Analytics", subtitle: "Deeper trends across operations and regions" },
  workflow: { title: "Workflow Monitor", subtitle: "Live view of the LangGraph pipeline" },
  chatbot: { title: "Chatbot", subtitle: "Laprenti SNOC — posez vos questions" },
  logs: { title: "System Logs", subtitle: "Raw pipeline and API logs" },
  settings: { title: "Settings", subtitle: "Preferences and access control" },
};

// Role-based page access: admins see everything, animateurs only the execute page.
const ADMIN_PAGES = ["dashboard", "pos", "email", "escalations", "execute", "snoc-logs", "logs", "analytics", "settings", "workflow", "chatbot"];
const ANIMATEUR_PAGES = ["execute"];

// Fallback screen shown for routes that exist in the URL but have no page wired up yet.
function PlaceholderPage({ id }: { id: string }) {
  return (
    <div>
      <div className="rounded-2xl shadow-[0_6px_20px_-8px_rgba(58,77,233,0.15)] border p-5 flex flex-col items-center justify-center text-center gap-3 py-16" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
        <div className="w-14 h-14 rounded-full flex items-center justify-center bg-[#F1ECE6]">
          <span className="text-2xl" style={{ color: "#56483B" }}>📋</span>
        </div>
        <p className="font-semibold text-[16px]" style={{ color: "#56483B" }}>
          {PAGE_META[id]?.title || "Page"} is ready to be wired up
        </p>
        <p className="text-[13px] max-w-[420px]" style={{ color: "var(--text-muted)" }}>
          This section shares the same layout and design system as the dashboard. Connect it to the SNOC API to populate it with live data.
        </p>
      </div>
    </div>
  );
}

// Route guard: redirects unauthenticated users to /login, and users whose
// role is not in allowedRoles to the dashboard.
function ProtectedRoute({ children, allowedRoles }: { children: React.ReactNode; allowedRoles?: string[] }) {
  const { isAuthenticated, user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return null;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (allowedRoles && user && !allowedRoles.includes(user.role)) {
    return <Navigate to="/dashboard" replace />;
  }

  return <>{children}</>;
}

// Route guard for the login page: authenticated users are sent back to the
// page they came from (or to /dashboard).
function PublicRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return null;
  }

  if (isAuthenticated) {
    const from = (location.state as any)?.from?.pathname || "/dashboard";
    return <Navigate to={from} replace />;
  }

  return <>{children}</>;
}

// Main authenticated shell: sidebar + top bar + the page matching the current
// route segment, plus the floating chat panel.
function AppLayout() {
  const { user, isAuthenticated, loading } = useAuth();
  const { dark, setDark } = useTheme();
  const location = useLocation();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const active = location.pathname.slice(1) || "dashboard";

  const onNavigate = useCallback((id: string, params?: { tab?: string; posCode?: string }) => {
    navigate('/' + id, { state: params });
  }, [navigate]);

  const role = user?.role || 'admin';
  const allowedPages = role === 'admin' ? ADMIN_PAGES : ANIMATEUR_PAGES;
  const meta = PAGE_META[active] || { title: "", subtitle: "" };

  // Redirect to the first allowed page if the current route is not permitted for the role.
  useEffect(() => {
    if (!isAuthenticated) return;
    if (!allowedPages.includes(active)) {
      window.location.href = "/" + allowedPages[0];
    }
  }, [isAuthenticated, role, active, allowedPages]);

  // Fetch the chatbot welcome summary exactly once per session and expose it via ChatContext.
  const { setWelcomeSummary } = useChat();
  const fetchedRef = useRef(false);
  useEffect(() => {
    if (!isAuthenticated || fetchedRef.current) return;
    fetchedRef.current = true;
    apiClient.get("/api/chat/welcome")
      .then((res) => setWelcomeSummary(res.data.summary))
      .catch(() => {});
  }, [isAuthenticated]);

  if (loading) return null;
  if (!isAuthenticated) return <LoginPage />;

  return (
    <div className="flex w-full min-h-screen" style={{ backgroundColor: "var(--bg)", fontFamily: "'Poppins', 'Inter', system-ui, sans-serif" }}>
      <Sidebar dark={dark} setDark={setDark} role={role} open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="flex-1 min-w-0">
        <Topbar title={meta.title} subtitle={meta.subtitle} onToggleSidebar={() => setSidebarOpen(v => !v)} />
        <div className="px-4 md:px-6 pb-10">
            {active === "dashboard" && <DashboardPage onNavigate={onNavigate} />}
            {active === "pos" && <POSAccountsPage />}
            {active === "email" && <EmailRequestsPage />}
            {active === "snoc-logs" && <SnocLogsPage />}
            {active === "logs" && <SystemLogsPage />}
            {active === "analytics" && <AnalyticsPage />}
            {active === "escalations" && <EscalationsPage />}
            {active === "execute" && <ExecuteOperationsPage defaultTab={(location.state as any)?.tab} prefillPosCode={(location.state as any)?.posCode} />}
            {active === "settings" && <SettingsPage />}
            {active === "workflow" && <WorkFlowMonitor />}
            {active === "chatbot" && <ChatPage />}
            {!allowedPages.includes(active) && <PlaceholderPage id={active} />}
        </div>
      </div>
      {active !== "chatbot" && <ChatPanel />}
    </div>
  );
}

// Page routing: the active route segment picks which page component renders.
export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ThemeProvider>
          <AutoRefreshProvider>
            <Routes>
              <Route path="/login" element={<PublicRoute><LoginPage /></PublicRoute>} />
              <Route path="/" element={<Navigate to="/login" replace />} />
              <Route path="/*" element={<ProtectedRoute><ChatProvider><AppLayout /></ChatProvider></ProtectedRoute>} />
            </Routes>
          </AutoRefreshProvider>
        </ThemeProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}