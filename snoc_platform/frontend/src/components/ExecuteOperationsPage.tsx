import { useState, useEffect, useRef } from "react";
import { Lock, KeyRound, Smartphone, Globe, Loader2, CheckCircle2, XCircle, Building2, MapPin, BadgeCheck, BadgeX, Shield } from "lucide-react";
import { accountsApi } from "../api/accounts";
import { unlockApi } from "../api/unlock";
import { lockApi } from "../api/lock";
import { passwordApi } from "../api/password";
import { otpApi } from "../api/otp";
import { vpnApi } from "../api/vpn";
import { dashboardApi } from "../api/dashboard";
import { eventBus, RT_EVENTS } from "../lib/eventBus";
import { useAuth } from "../context/AuthContext";
import type { Account } from "../types";

// Tab ids for the five manual operation types
type TabId = "unlock" | "password" | "otp" | "vpn" | "lock";

interface TabConfig {
  id: TabId;
  label: string;
  color: string;
  icon: typeof Lock;
  adminOnly?: boolean;
}

// Tab definitions for the operation cards; the "lock" tab is admin-only
const TABS: TabConfig[] = [
  { id: "unlock", label: "Unlock Account", color: "#56483B", icon: Lock },
  { id: "password", label: "Reset Password", color: "#56483B", icon: KeyRound },
  { id: "otp", label: "Update OTP", color: "#56483B", icon: Smartphone },
  { id: "vpn", label: "Create VPN", color: "#56483B", icon: Globe },
  { id: "lock", label: "Lock Account", color: "#DC2626", icon: Shield, adminOnly: true },
];

interface FieldDef {
  key: string;
  label: string;
  placeholder: string;
  type?: string;
  required?: boolean;
}

// Form field definitions per operation type
const FIELDS: Record<TabId, FieldDef[]> = {
  unlock: [
    { key: "pos_code", label: "POS Code", placeholder: "Enter POS code", required: true },
  ],
  password: [
    { key: "pos_code", label: "POS Code", placeholder: "Enter POS code", required: true },
  ],
  otp: [
    { key: "pos_code", label: "POS Code", placeholder: "Enter POS code", required: true },
    { key: "otp_number", label: "OTP Number", placeholder: "Enter new OTP number", required: true },
  ],
  vpn: [
    { key: "pos_code", label: "POS Code", placeholder: "Enter POS code", required: true },
    { key: "pos_name", label: "POS Name", placeholder: "Enter POS name", required: true },
    { key: "region", label: "Region", placeholder: "Enter region", required: true },
    { key: "phone", label: "Phone (optional)", placeholder: "Enter phone number" },
    { key: "email", label: "Email (optional)", placeholder: "Enter email address", type: "email" },
  ],
  lock: [
    { key: "pos_code", label: "POS Code", placeholder: "Enter POS code", required: true },
  ],
};

const BUTTON_LABELS: Record<TabId, string> = {
  unlock: "Execute Unlock",
  password: "Reset Password",
  otp: "Update OTP",
  vpn: "Create VPN Account",
  lock: "Lock Account",
};

// Manual execution page: one form per operation type (unlock, password, OTP, VPN, lock).
// defaultTab / prefillPosCode arrive via navigation state from the POS table
export function ExecuteOperationsPage({ defaultTab, prefillPosCode }: { defaultTab?: string; prefillPosCode?: string }) {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const [activeTab, setActiveTab] = useState<TabId>((defaultTab as TabId) || "unlock");
  const [values, setValues] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{ type: "success" | "error"; message: string } | null>(null);
  const [preview, setPreview] = useState<{ loading: boolean; account: Account | null; error: string | null }>({ loading: false, account: null, error: null });
  const debounceRef = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  // Reset the form (and preview) whenever the tab or the prefilled POS code changes
  useEffect(() => {
    setValues({});
    setResult(null);
    setPreview({ loading: false, account: null, error: null });
    if (prefillPosCode) {
      setValues((prev) => ({ ...prev, pos_code: prefillPosCode }));
    }
  }, [activeTab, prefillPosCode]);

  const posCode = values.pos_code?.trim() || "";

  // Debounced (500ms) account lookup by POS code for the live preview box;
  // validation later relies on whether the account exists or not
  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    if (!posCode) {
      setPreview({ loading: false, account: null, error: null });
      return;
    }
    setPreview({ loading: true, account: null, error: null });
    debounceRef.current = setTimeout(async () => {
      try {
        const account = await accountsApi.getByPosCode(posCode);
        setPreview({ loading: false, account, error: null });
      } catch {
        setPreview({ loading: false, account: null, error: "Account not found" });
      }
    }, 500);
    return () => { if (debounceRef.current) clearTimeout(debounceRef.current); };
  }, [posCode]);

  const handleChange = (key: string, value: string) => {
    setValues((prev) => ({ ...prev, [key]: value }));
    if (result) setResult(null);
  };

  // Filter tabs based on user role
  const visibleTabs = TABS.filter(t => !t.adminOnly || isAdmin);

  // Ensure activeTab is valid for current user role
  useEffect(() => {
    if (!visibleTabs.some(t => t.id === activeTab)) {
      setActiveTab(visibleTabs[0]?.id || "unlock");
    }
  }, [isAdmin, activeTab]);

  // Deterministic client-side validation before calling the API: all required fields
  // filled, plus the POS existence rule (must NOT exist for VPN, must exist otherwise)
  const validate = (): string | null => {
    const fields = FIELDS[activeTab];
    for (const f of fields) {
      if (f.required && !values[f.key]?.trim()) {
        return `${f.label} is required`;
      }
    }
    if (activeTab === "vpn") {
      if (preview.account) return "POS code already exists";
    } else {
      if (!preview.account) return "POS code not found in the system";
    }
    return null;
  };

  // Runs the selected operation against the SNOC API, then emits real-time events and a
  // notification so other pages (dashboard, pipeline board) refresh immediately
  const execute = async () => {
    const error = validate();
    if (error) { setResult({ type: "error", message: error }); return; }
    setLoading(true);
    setResult(null);
    try {
      let res;
      switch (activeTab) {
        case "unlock":
          res = await unlockApi.unlock({ pos_code: posCode, region: preview.account?.region || "" });
          break;
        case "password":
          res = await passwordApi.reset({ pos_code: posCode });
          break;
        case "otp":
          res = await otpApi.update({ pos_code: posCode, otp_number: values.otp_number });
          break;
        case "vpn":
          res = await vpnApi.create({
            pos_code: posCode,
            pos_name: values.pos_name,
            region: values.region,
            phone: values.phone || undefined,
            email: values.email || undefined,
          });
          break;
        case "lock":
          res = await lockApi.lock(posCode);
          break;
      }
      if (res.success) {
        setResult({ type: "success", message: res.message });
        setValues({});
        setPreview({ loading: false, account: null, error: null });
        
        // Emit real-time events for immediate UI updates
        const posCode = values.pos_code?.trim() || "";
        const operationType = activeTab;
        
        eventBus.emit(RT_EVENTS.OPERATION_COMPLETED, { 
          type: operationType, 
          posCode, 
          message: res.message,
          success: true 
        });
        eventBus.emit(RT_EVENTS.ACCOUNT_STATS_CHANGED);
        eventBus.emit(RT_EVENTS.KPI_REFRESH);
        
        // Specific events based on operation type
        if (operationType === "unlock") {
          eventBus.emit(RT_EVENTS.ACCOUNT_UNLOCKED, { posCode, message: res.message });
        } else if (operationType === "password") {
          eventBus.emit(RT_EVENTS.PASSWORD_RESET, { posCode, message: res.message });
        } else if (operationType === "otp") {
          eventBus.emit(RT_EVENTS.OTP_UPDATED, { posCode, message: res.message });
        } else if (operationType === "vpn") {
          eventBus.emit(RT_EVENTS.VPN_CREATED, { posCode, message: res.message });
        }
        
        // Create notification for successful operation
        try {
          const newNotification = await dashboardApi.createNotification({
            title: `Operation Completed: ${BUTTON_LABELS[activeTab]}`,
            message: res.message,
            type: "success",
            severity: "low",
          });
          window.dispatchEvent(new CustomEvent('notification:new', { detail: newNotification }));
        } catch {
          // Silently fail notification creation
        }
      } else {
        setResult({ type: "error", message: res.message });
      }
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setResult({ type: "error", message: detail || "Request failed" });
    } finally {
      setLoading(false);
    }
  };

  // Current tab's fields + whether all required ones are filled (drives the submit button)
  const fields = FIELDS[activeTab];
  const allRequiredFilled = fields.filter((f) => f.required).every((f) => values[f.key]?.trim());
  const currentTab = visibleTabs.find((t) => t.id === activeTab) || visibleTabs[0];

  return (
    <div>
      <div className="flex flex-col gap-6">
        {/* Operation type cards */}
        <div className="flex flex-wrap gap-4">
          {visibleTabs.map((t) => {
            const Icon = t.icon;
            const isActive = activeTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id)}
                className="min-w-[200px] flex-1 rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] p-4 flex items-center gap-4 transition-all duration-200 cursor-pointer text-left"
                style={{
                  backgroundColor: isActive ? "var(--card)" : "var(--card)",
                  boxShadow: isActive
                    ? `0 0 0 2px ${t.color}, 0 4px 10px -4px rgba(0,0,0,0.1)`
                    : "0 4px 10px -4px rgba(0,0,0,0.1)",
                  opacity: isActive ? 1 : 0.6,
                }}
                onMouseEnter={(e) => { e.currentTarget.style.opacity = "1"; }}
                onMouseLeave={(e) => { e.currentTarget.style.opacity = isActive ? "1" : "0.6"; }}
              >
                <div className="size-[46px] rounded-xl flex items-center justify-center shrink-0" style={{ backgroundColor: `${t.color}15` }}>
                  <Icon size={22} color={t.color} />
                </div>
                <div>
                  <p className="text-[14px] font-semibold" style={{ color: "var(--text)" }}>{t.label}</p>
                </div>
              </button>
            );
          })}
        </div>

        {/* Operation form card */}
        <div className="rounded-[13px] shadow overflow-hidden" style={{ backgroundColor: "var(--card)" }}>
          <div className="px-6 py-5 flex items-center gap-3" style={{ borderBottom: "1px solid var(--border)" }}>
            <div className="size-10 rounded-lg flex items-center justify-center" style={{ backgroundColor: `${currentTab.color}15` }}>
              <currentTab.icon size={20} color={currentTab.color} />
            </div>
            <span className="text-[16px] font-semibold" style={{ color: "var(--text)" }}>{currentTab.label}</span>
          </div>

          <div className="p-6 space-y-5">
            {fields.map((f) => (
              <div key={f.key}>
                <label className="block text-[12px] font-medium mb-1.5" style={{ color: "var(--text-muted)" }}>{f.label}</label>
                <input
                  type={f.type || "text"}
                  value={values[f.key] || ""}
                  onChange={(e) => handleChange(f.key, e.target.value)}
                  placeholder={f.placeholder}
                  className="w-full rounded-lg px-4 py-2.5 text-[14px] font-display outline-none transition-all duration-200"
                  style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }}
                />
              </div>
            ))}

            {/* Account preview box (non-VPN tabs): shows the looked-up account or an error */}
            {activeTab !== "vpn" && posCode && (
              <div className="rounded-lg border p-4" style={{ borderColor: preview.account ? "#DCFCE7" : preview.error ? "#FEE2E2" : "var(--border)", backgroundColor: preview.loading ? "var(--input-bg)" : "transparent" }}>
                {preview.loading ? (
                  <div className="flex items-center gap-3">
                    <Loader2 size={18} className="animate-spin" style={{ color: "var(--text-muted)" }} />
                    <span className="text-[13px]" style={{ color: "var(--text-muted)" }}>Looking up account...</span>
                  </div>
                ) : preview.account ? (
                  <div className="flex items-start gap-3">
                    <BadgeCheck size={20} className="text-[#16A34A] shrink-0 mt-0.5" />
                    <div className="flex-1 min-w-0">
                      <p className="text-[14px] font-semibold" style={{ color: "var(--text)" }}>{preview.account.owner} · {preview.account.pos_code}</p>
                      <div className="flex items-center gap-4 mt-1 text-[13px]" style={{ color: "var(--text-muted)" }}>
                        <span className="flex items-center gap-1"><MapPin size={13} /> {preview.account.region}</span>
                        <span className="flex items-center gap-1">
                          <Building2 size={13} />
                          Status: <span className={preview.account.status === "unlocked" ? "text-[#16A34A]" : "text-[#DC2626]"}>{preview.account.status}</span>
                        </span>
                      </div>
                    </div>
                  </div>
                ) : preview.error ? (
                  <div className="flex items-center gap-3">
                    <BadgeX size={18} className="text-[#DC2626] shrink-0" />
                    <span className="text-[13px] text-[#DC2626]">{preview.error}</span>
                  </div>
                ) : null}
              </div>
            )}

            {/* VPN-specific warning when the POS code already exists */}
            {activeTab === "vpn" && posCode && preview.account && (
              <div className="rounded-lg border border-[#FEE2E2] bg-[#FEF2F2] p-4 flex items-start gap-3">
                <BadgeX size={18} className="text-[#DC2626] shrink-0 mt-0.5" />
                <span className="text-[13px] text-[#DC2626]">POS code "{posCode}" already exists. Create VPN requires a unique POS code.</span>
              </div>
            )}

            {result && (
              <div className={`flex items-start gap-2 p-4 rounded-lg text-[14px] ${result.type === "success" ? "bg-[#DCFCE7] text-[#16A34A]" : "bg-[#FEE2E2] text-[#DC2626]"}`}>
                {result.type === "success" ? <CheckCircle2 size={18} className="shrink-0 mt-0.5" /> : <XCircle size={18} className="shrink-0 mt-0.5" />}
                <span>{result.message}</span>
              </div>
            )}

            <button
              onClick={execute}
              disabled={!allRequiredFilled || loading}
              className="w-full flex items-center justify-center gap-2 rounded-lg px-5 py-3 text-[15px] font-medium transition-all duration-200 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
              style={{ backgroundColor: currentTab.color, color: "#fff" }}
            >
              {loading ? (
                <>
                  <Loader2 size={18} className="animate-spin" />
                  Processing...
                </>
              ) : (
                BUTTON_LABELS[activeTab]
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
