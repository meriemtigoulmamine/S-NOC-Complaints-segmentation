import { useState, useEffect } from "react";
import { User, Mail, Lock, KeyRound, Settings2, Shield, Loader2, CheckCircle2, XCircle, Eye, EyeOff, Copy, Check, List, ChevronDown } from "lucide-react";
import { settingsApi } from "../api/settings";

// Transient toast that auto-dismisses after 4 seconds
function Toast({ message, type, onClose }: { message: string; type: "success" | "error"; onClose: () => void }) {
  useEffect(() => { const t = setTimeout(onClose, 4000); return () => clearTimeout(t); }, [onClose]);
  return (
    <div className="fixed bottom-6 right-6 z-50 animate-slide-up flex items-center gap-3 px-5 py-3.5 rounded-xl shadow-lg text-[14px] font-medium" style={{ backgroundColor: type === "success" ? "var(--toast-success-bg)" : "var(--toast-error-bg)", border: `1px solid ${type === "success" ? "var(--toast-success-border)" : "var(--toast-error-border)"}`, color: type === "success" ? "var(--toast-success-text)" : "var(--toast-error-text)" }}>
      {type === "success" ? <CheckCircle2 size={20} /> : <XCircle size={20} />}
      {message}
    </div>
  );
}

// Labeled text/number/password input wrapper used across the settings sections
function Input({ label, value, onChange, type = "text", placeholder, disabled }: { label: string; value: string; onChange: (v: string) => void; type?: string; placeholder?: string; disabled?: boolean }) {
  return (
    <div>
      <label className="block text-[12px] font-medium mb-1.5" style={{ color: "var(--text-muted)" }}>{label}</label>
      <input type={type} value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} disabled={disabled} className="w-full rounded-lg px-4 py-2.5 text-[14px] outline-none transition-all duration-200 disabled:opacity-50" style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }} />
    </div>
  );
}

// Settings page: tabbed sections (profile, password, email config, preferences,
// security, API docs). Each section loads/saves its own data via settingsApi
export function SettingsPage() {
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);
  const showToast = (message: string, type: "success" | "error") => setToast({ message, type });
  const [activeSection, setActiveSection] = useState("profile");

  return (
    <div className="px-4 md:px-6 pb-10">
      <div className="flex flex-col gap-6">
        <div className="flex flex-wrap gap-1 p-1 rounded-xl" style={{ backgroundColor: "var(--input-bg)" }}>
          {[
            { id: "profile", label: "Profile", icon: User },
            { id: "password", label: "Password", icon: Lock },
            { id: "email", label: "Email Config", icon: Mail },
            { id: "preferences", label: "Preferences", icon: Settings2 },
            { id: "security", label: "Security", icon: Shield },
            { id: "endpoints", label: "API Docs", icon: List },
          ].map((s) => {
            const Icon = s.icon;
            const isActive = activeSection === s.id;
            return (
              <button key={s.id} onClick={() => setActiveSection(s.id)} className="flex items-center gap-2 px-4 py-2.5 rounded-lg text-[13px] font-medium whitespace-nowrap transition-all duration-200 cursor-pointer" style={{ backgroundColor: isActive ? "var(--card)" : "transparent", color: isActive ? "#C60000" : "var(--text-muted)", boxShadow: isActive ? "0 1px 4px rgba(0,0,0,0.08)" : "none" }}>
                <Icon size={16} /> {s.label}
              </button>
            );
          })}
        </div>

        <div className="min-h-[350px]">
          {activeSection === "profile" && <ProfileSection showToast={showToast} />}
          {activeSection === "password" && <PasswordSection showToast={showToast} />}
          {activeSection === "email" && <EmailConfigSection showToast={showToast} />}
          {activeSection === "preferences" && <PreferencesSection showToast={showToast} />}
          {activeSection === "security" && <SecuritySection showToast={showToast} />}
          {activeSection === "endpoints" && <EndpointsSection />}
        </div>
      </div>
      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />}
    </div>
  );
}

// Card wrapper used by every settings section (icon header + body)
function Card({ icon: Icon, title, description, children }: { icon: typeof User; title: string; description?: string; children: React.ReactNode }) {
  return (
    <div className="rounded-2xl shadow-[0_4px_10px_-4px_rgba(0,0,0,0.1)] overflow-hidden" style={{ backgroundColor: "var(--card)" }}>
      <div className="px-6 py-5 flex items-center gap-3" style={{ borderBottom: "1px solid var(--border)" }}>
        <div className="size-10 rounded-lg flex items-center justify-center shrink-0" style={{ backgroundColor: "#C6000015" }}>
          <Icon size={20} color="#C60000" />
        </div>
        <div>
          <span className="text-[16px] font-semibold" style={{ color: "var(--text)" }}>{title}</span>
          {description && <p className="text-[12px]" style={{ color: "var(--text-muted)" }}>{description}</p>}
        </div>
      </div>
      <div className="p-6 space-y-4">
        {children}
      </div>
    </div>
  );
}

// Profile section: loads the profile on mount and saves username/email
function ProfileSection({ showToast }: { showToast: (msg: string, type: "success" | "error") => void }) {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("");

  useEffect(() => {
    settingsApi.getProfile()
      .then((p) => { setUsername(p.username); setEmail(p.email); setRole(p.role); })
      .catch(() => showToast("Failed to load profile", "error"))
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async () => {
    setSaving(true);
    try {
      await settingsApi.updateProfile({ username, email });
      showToast("Profile updated successfully", "success");
    } catch { showToast("Failed to update profile", "error"); }
    finally { setSaving(false); }
  };

  if (loading) return <Card icon={User} title="Profile"><div className="animate-pulse space-y-4"><div className="h-10 rounded-lg" style={{ backgroundColor: "var(--border)" }} /><div className="h-10 rounded-lg" style={{ backgroundColor: "var(--border)" }} /></div></Card>;

  return (
    <Card icon={User} title="Profile" description="Manage your account information">
      <div className="flex items-center gap-4 pb-6" style={{ borderBottom: "1px solid var(--border)" }}>
        <div className="size-16 rounded-full flex items-center justify-center text-2xl font-bold shrink-0" style={{ backgroundColor: "#C60000", color: "#fff" }}>
          {username[0]?.toUpperCase() || "A"}
        </div>
        <div>
          <p className="text-[18px] font-semibold" style={{ color: "var(--text)" }}>{username}</p>
          <p className="text-[13px]" style={{ color: "var(--text-muted)" }}>{role} &middot; {email}</p>
        </div>
      </div>
      <div className="space-y-4">
        <Input label="Username" value={username} onChange={setUsername} />
        <Input label="Email Address" value={email} onChange={setEmail} type="email" />
        <button onClick={handleSave} disabled={saving} className="flex items-center justify-center gap-2 px-6 py-2.5 rounded-lg text-[14px] font-medium transition-all duration-200 cursor-pointer disabled:opacity-50" style={{ backgroundColor: "#C60000", color: "#fff" }}>
          {saving ? <Loader2 size={16} className="animate-spin" /> : null}
          {saving ? "Saving..." : "Save Changes"}
        </button>
      </div>
    </Card>
  );
}

// Password change: client-side match and minimum-length checks before calling the API
function PasswordSection({ showToast }: { showToast: (msg: string, type: "success" | "error") => void }) {
  const [saving, setSaving] = useState(false);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [show, setShow] = useState(false);

  const handleSave = async () => {
    if (newPassword !== confirmPassword) { showToast("New passwords do not match", "error"); return; }
    if (newPassword.length < 6) { showToast("Password must be at least 6 characters", "error"); return; }
    setSaving(true);
    try {
      await settingsApi.changePassword({ current_password: currentPassword, new_password: newPassword, confirm_password: confirmPassword });
      showToast("Password changed successfully", "success");
      setCurrentPassword(""); setNewPassword(""); setConfirmPassword("");
    } catch { showToast("Failed to change password", "error"); }
    finally { setSaving(false); }
  };

  const match = newPassword && confirmPassword;
  const matchOk = match && newPassword === confirmPassword;
  const matchBad = match && newPassword !== confirmPassword;

  return (
    <Card icon={Lock} title="Change Password" description="Update your account password">
      <div className="relative">
        <label className="block text-[12px] font-medium mb-1.5" style={{ color: "var(--text-muted)" }}>Current Password</label>
        <input type={show ? "text" : "password"} value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} placeholder="Enter current password" className="w-full rounded-lg px-4 py-2.5 text-[14px] outline-none pr-10" style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }} />
        <button onClick={() => setShow(!show)} className="absolute right-3 top-[34px] cursor-pointer" style={{ color: "var(--text-muted)" }}>
          {show ? <EyeOff size={16} /> : <Eye size={16} />}
        </button>
      </div>
      <div className="relative">
        <label className="block text-[12px] font-medium mb-1.5" style={{ color: "var(--text-muted)" }}>New Password</label>
        <input type={show ? "text" : "password"} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="Enter new password (min 6 characters)" className="w-full rounded-lg px-4 py-2.5 text-[14px] outline-none pr-10" style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }} />
        <button onClick={() => setShow(!show)} className="absolute right-3 top-[34px] cursor-pointer" style={{ color: "var(--text-muted)" }}>
          {show ? <EyeOff size={16} /> : <Eye size={16} />}
        </button>
      </div>
      <div className="relative">
        <label className="block text-[12px] font-medium mb-1.5" style={{ color: "var(--text-muted)" }}>Confirm New Password</label>
        <input type={show ? "text" : "password"} value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} placeholder="Confirm new password" className="w-full rounded-lg px-4 py-2.5 text-[14px] outline-none pr-10" style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }} />
        <div className="absolute right-3 top-[34px]">
          {matchOk && <Check size={16} style={{ color: "#16A34A" }} />}
          {matchBad && <XCircle size={16} style={{ color: "#DC2626" }} />}
        </div>
      </div>
      {matchBad && <p className="text-[12px] flex items-center gap-1.5" style={{ color: "#DC2626" }}><XCircle size={14} /> Passwords do not match</p>}
      {matchOk && <p className="text-[12px] flex items-center gap-1.5" style={{ color: "#16A34A" }}><Check size={14} /> Passwords match</p>}
      <button onClick={handleSave} disabled={saving || !currentPassword || !newPassword || !confirmPassword} className="flex items-center justify-center gap-2 px-6 py-2.5 rounded-lg text-[14px] font-medium transition-all duration-200 cursor-pointer disabled:opacity-50" style={{ backgroundColor: "#C60000", color: "#fff" }}>
        {saving ? <Loader2 size={16} className="animate-spin" /> : null}
        {saving ? "Changing..." : "Change Password"}
      </button>
    </Card>
  );
}

// Gmail IMAP/SMTP ingestion configuration (load on mount, save on demand)
function EmailConfigSection({ showToast }: { showToast: (msg: string, type: "success" | "error") => void }) {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [config, setConfig] = useState({ gmail_email: "", gmail_app_password: "", smtp_host: "", smtp_port: 587, mail_from: "", poll_interval: 120 });

  useEffect(() => {
    settingsApi.getEmailConfig()
      .then(setConfig)
      .catch(() => showToast("Failed to load email config", "error"))
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async () => {
    setSaving(true);
    try {
      await settingsApi.updateEmailConfig(config);
      showToast("Email configuration saved", "success");
    } catch { showToast("Failed to save email config", "error"); }
    finally { setSaving(false); }
  };

  if (loading) return <Card icon={Mail} title="Email Configuration"><div className="animate-pulse space-y-4"><div className="h-10 rounded-lg" style={{ backgroundColor: "var(--border)" }} /><div className="h-10 rounded-lg" style={{ backgroundColor: "var(--border)" }} /></div></Card>;

  return (
    <Card icon={Mail} title="Email Configuration" description="Gmail IMAP/SMTP settings for email ingestion">
      <Input label="Gmail Email" value={config.gmail_email} onChange={(v) => setConfig({ ...config, gmail_email: v })} />
      <Input label="App Password" value={config.gmail_app_password} onChange={(v) => setConfig({ ...config, gmail_app_password: v })} type="password" placeholder="********" />
      <div className="grid grid-cols-2 gap-4">
        <Input label="SMTP Host" value={config.smtp_host} onChange={(v) => setConfig({ ...config, smtp_host: v })} />
        <Input label="SMTP Port" value={String(config.smtp_port)} onChange={(v) => setConfig({ ...config, smtp_port: parseInt(v) || 587 })} />
      </div>
      <Input label="From Address" value={config.mail_from} onChange={(v) => setConfig({ ...config, mail_from: v })} />
      <Input label="Poll Interval (seconds)" value={String(config.poll_interval)} onChange={(v) => setConfig({ ...config, poll_interval: parseInt(v) || 120 })} />
      <button onClick={handleSave} disabled={saving} className="flex items-center justify-center gap-2 px-6 py-2.5 rounded-lg text-[14px] font-medium transition-all duration-200 cursor-pointer disabled:opacity-50" style={{ backgroundColor: "#C60000", color: "#fff" }}>
        {saving ? <Loader2 size={16} className="animate-spin" /> : null}
        {saving ? "Saving..." : "Save Configuration"}
      </button>
    </Card>
  );
}

// System preferences: log level, max replies per thread, LLM provider (load/save)
function PreferencesSection({ showToast }: { showToast: (msg: string, type: "success" | "error") => void }) {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [prefs, setPrefs] = useState({ log_level: "INFO", max_replies_per_thread: 5, llm_provider: "gemini", theme: "light" });

  useEffect(() => {
    settingsApi.getPreferences()
      .then(setPrefs)
      .catch(() => showToast("Failed to load preferences", "error"))
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async () => {
    setSaving(true);
    try {
      await settingsApi.updatePreferences(prefs);
      showToast("Preferences saved", "success");
    } catch { showToast("Failed to save preferences", "error"); }
    finally { setSaving(false); }
  };

  if (loading) return <Card icon={Settings2} title="Preferences"><div className="animate-pulse space-y-4"><div className="h-10 rounded-lg" style={{ backgroundColor: "var(--border)" }} /><div className="h-10 rounded-lg" style={{ backgroundColor: "var(--border)" }} /></div></Card>;

  return (
    <Card icon={Settings2} title="Preferences" description="System-wide configuration options">
      <div>
        <label className="block text-[12px] font-medium mb-1.5" style={{ color: "var(--text-muted)" }}>Log Level</label>
        <select value={prefs.log_level} onChange={(e) => setPrefs({ ...prefs, log_level: e.target.value })} className="w-full rounded-lg px-4 py-2.5 text-[14px] outline-none" style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }}>
          {["DEBUG", "INFO", "WARNING", "ERROR"].map((l) => <option key={l} value={l}>{l}</option>)}
        </select>
      </div>
      <div>
        <label className="block text-[12px] font-medium mb-1.5" style={{ color: "var(--text-muted)" }}>Max Replies Per Thread</label>
        <input type="number" value={prefs.max_replies_per_thread} onChange={(e) => setPrefs({ ...prefs, max_replies_per_thread: parseInt(e.target.value) || 5 })} className="w-full rounded-lg px-4 py-2.5 text-[14px] outline-none" style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }} />
      </div>
      <div>
        <label className="block text-[12px] font-medium mb-1.5" style={{ color: "var(--text-muted)" }}>LLM Provider</label>
        <select value={prefs.llm_provider} onChange={(e) => setPrefs({ ...prefs, llm_provider: e.target.value })} className="w-full rounded-lg px-4 py-2.5 text-[14px] outline-none" style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }}>
          <option value="gemini">Google Gemini</option>
          <option value="openai">OpenAI Compatible</option>
          <option value="local">Local LLM</option>
        </select>
      </div>
      <button onClick={handleSave} disabled={saving} className="flex items-center justify-center gap-2 px-6 py-2.5 rounded-lg text-[14px] font-medium transition-all duration-200 cursor-pointer disabled:opacity-50" style={{ backgroundColor: "#C60000", color: "#fff" }}>
        {saving ? <Loader2 size={16} className="animate-spin" /> : null}
        {saving ? "Saving..." : "Save Preferences"}
      </button>
    </Card>
  );
}

// Security section: API key display/copy/regenerate, session timeout, and a 2FA toggle
// (the toggle only updates local UI state; nothing is persisted for it)
function SecuritySection({ showToast }: { showToast: (msg: string, type: "success" | "error") => void }) {
  const [loading, setLoading] = useState(true);
  const [apiKey, setApiKey] = useState("");
  const [twoFactor, setTwoFactor] = useState(false);
  const [sessionTimeout, setSessionTimeout] = useState(60);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    settingsApi.getSecurity()
      .then((s) => { setApiKey(s.api_key); setTwoFactor(s.two_factor_enabled); setSessionTimeout(s.session_timeout_minutes); })
      .catch(() => showToast("Failed to load security settings", "error"))
      .finally(() => setLoading(false));
  }, []);

  const handleRegenerate = async () => {
    try {
      const res = await settingsApi.regenerateApiKey();
      setApiKey(res.api_key);
      showToast("New API key generated", "success");
    } catch { showToast("Failed to regenerate API key", "error"); }
  };

  const handleCopy = () => {
    navigator.clipboard.writeText(apiKey);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  if (loading) return <Card icon={Shield} title="Security"><div className="animate-pulse space-y-4"><div className="h-10 rounded-lg" style={{ backgroundColor: "var(--border)" }} /><div className="h-10 rounded-lg" style={{ backgroundColor: "var(--border)" }} /></div></Card>;

  return (
    <Card icon={Shield} title="Security" description="API keys and access control">
      <div>
        <label className="block text-[12px] font-medium mb-1.5" style={{ color: "var(--text-muted)" }}>API Key</label>
        <div className="flex items-center gap-2">
          <code className="flex-1 text-[13px] px-4 py-2.5 rounded-lg font-mono truncate" style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }}>
            {apiKey}
          </code>
          <button onClick={handleCopy} className="flex items-center gap-1.5 px-3 py-2.5 rounded-lg text-[11px] font-medium transition-all cursor-pointer" style={{ backgroundColor: "var(--input-bg)", color: copied ? "#16A34A" : "var(--text-muted)" }}>
            {copied ? <Check size={14} /> : <Copy size={14} />}
          </button>
        </div>
        <button onClick={handleRegenerate} className="mt-3 flex items-center gap-2 px-4 py-2 rounded-lg text-[12px] font-medium transition-all cursor-pointer" style={{ backgroundColor: "#FEE2E2", color: "#DC2626" }}>
          <KeyRound size={14} /> Regenerate API Key
        </button>
      </div>

      <div>
        <label className="block text-[12px] font-medium mb-1.5" style={{ color: "var(--text-muted)" }}>Session Timeout (minutes)</label>
        <input type="number" value={sessionTimeout} onChange={(e) => setSessionTimeout(parseInt(e.target.value) || 60)} className="w-full rounded-lg px-4 py-2.5 text-[14px] outline-none" style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }} />
      </div>

      <div className="flex items-center justify-between p-4 rounded-lg" style={{ backgroundColor: "var(--input-bg)" }}>
        <div className="flex items-center gap-3">
          <Shield size={18} style={{ color: "var(--text-muted)" }} />
          <div>
            <p className="text-[14px] font-medium" style={{ color: "var(--text)" }}>Two-Factor Authentication</p>
            <p className="text-[12px]" style={{ color: "var(--text-muted)" }}>Add an extra layer of security</p>
          </div>
        </div>
        <div className="flex gap-[4px] p-[2px] rounded-lg" style={{ backgroundColor: "var(--card)" }}>
          <button
            onClick={() => setTwoFactor(false)}
            className="flex items-center gap-1 px-3 py-[5px] rounded-md text-[11px] font-medium cursor-pointer transition-colors duration-200"
            style={{ backgroundColor: !twoFactor ? "#C60000" : "transparent", color: !twoFactor ? "#fff" : "var(--text-muted)" }}
          >Off</button>
          <button
            onClick={() => setTwoFactor(true)}
            className="flex items-center gap-1 px-3 py-[5px] rounded-md text-[11px] font-medium cursor-pointer transition-colors duration-200"
            style={{ backgroundColor: twoFactor ? "#C60000" : "transparent", color: twoFactor ? "#fff" : "var(--text-muted)" }}
          >On</button>
        </div>
      </div>
    </Card>
  );
}

// Colors for the HTTP method badges in the API docs
const METHOD_STYLES: Record<string, { bg: string; text: string }> = {
  GET: { bg: "#DCFCE7", text: "#16A34A" },
  POST: { bg: "#DBEAFE", text: "#2563EB" },
  PUT: { bg: "#FEF3C7", text: "#D97706" },
  DELETE: { bg: "#FEE2E2", text: "#DC2626" },
};

interface EndpointDetail {
  method: string;
  group: string;
  path: string;
  description: string;
  payload?: string;
  response?: string;
  notes?: string;
}

// Static endpoint reference list rendered by the API Docs section
const ENDPOINTS: EndpointDetail[] = [
  { method: "GET", group: "Root", path: "/", description: "Page d'accueil de l'API" },
  { method: "GET", group: "Root", path: "/health", description: "Vérification de l'état de santé du service" },
  { method: "POST", group: "Auth", path: "/api/auth/login", description: "Authentifie un utilisateur et retourne un token JWT.", payload: `{ "email": "admin@snoc.dz", "password": "admin123" }`, response: `{ "token": "eyJ...", "email": "admin@snoc.dz", "name": "Admin SNOC", "role": "admin" }`, notes: "Les tokens JWT expirent après 24 heures." },
  { method: "GET", group: "Auth", path: "/api/auth/me", description: "Retourne le profil de l'utilisateur connecté via le token JWT.", notes: "Header requis : Authorization: Bearer <token>" },
  { method: "GET", group: "Accounts", path: "/api/accounts/", description: "Liste tous les comptes POS avec leurs détails." },
  { method: "POST", group: "Accounts", path: "/api/accounts/", description: "Initialise et crée un compte POS.", payload: `{ "pos_code": "10024501", "pos_name": "PDV STAR ALGER", "region": "centre", "phone": "0550000000", "email": "pdv@exemple.dz", "password": "pass123" }`, response: `{ "id": "uuid", "pos_code": "10024501", ... }`, notes: "Le champ region accepte : centre, ouest, est, sud." },
  { method: "GET", group: "Accounts", path: "/api/accounts/stats", description: "Retourne les statistiques globales.", response: `{ "total": 42, "unlocked": 35, "locked": 7 }` },
  { method: "GET", group: "Accounts", path: "/api/accounts/{pos_code}", description: "Retourne les détails d'un compte POS spécifique.", notes: "Exemple : /api/accounts/10024501" },
  { method: "POST", group: "Accounts", path: "/api/accounts/{pos_code}/lock", description: "Verrouille le compte associé au POS code.", response: `{ "success": true, "message": "Compte 10024501 verrouillé avec succès." }` },
  { method: "POST", group: "Accounts", path: "/api/accounts/{pos_code}/unlock", description: "Débloque immédiatement le compte associé au POS code.", response: `{ "success": true, "message": "Compte 10024501 débloqué avec succès." }` },
  { method: "POST", group: "VPN", path: "/api/accounts/vpn/", description: "Crée un accès VPN pour le point de vente spécifié.", payload: `{ "pos_code": "10024501", "pos_name": "PDV STAR ALGER", "region": "centre", "phone": "0550000000", "email": "pdv@exemple.dz" }` },
  { method: "POST", group: "Unlock", path: "/api/accounts/unlock/", description: "Déverrouille un compte POS via payload JSON.", payload: `{ "pos_code": "10024501", "region": "centre" }` },
  { method: "POST", group: "OTP", path: "/api/accounts/otp/", description: "Met à jour et synchronise la nouvelle valeur d'OTP.", payload: `{ "pos_code": "10024501", "otp_number": "777123456" }` },
  { method: "POST", group: "Password", path: "/api/accounts/password/", description: "Déclenche la réinitialisation du mot de passe.", payload: `{ "pos_code": "10024501", "email": "pdv@exemple.dz" }` },
  { method: "POST", group: "Escalate", path: "/api/accounts/escalate/", description: "Crée une alerte d'escalade.", payload: `{ "email_id": "msg123", "reason": "Réclamation non résolue", "pos_code": "10024501" }` },
  { method: "GET", group: "Escalate", path: "/api/accounts/escalate/", description: "Liste toutes les demandes d'escalade." },
  { method: "GET", group: "Operations", path: "/api/operations/recent", description: "Retourne les opérations récentes." },
  { method: "GET", group: "Operations", path: "/api/operations/by-type", description: "Regroupe les opérations par type." },
  { method: "GET", group: "Operations", path: "/api/operations/logs", description: "Retourne l'historique complet des opérations." },
  { method: "GET", group: "Operations", path: "/api/operations/{pos_code}", description: "Retourne les opérations pour un POS spécifique." },
  { method: "GET", group: "Dashboard", path: "/api/dashboard/kpis", description: "KPI principaux du tableau de bord." },
  { method: "GET", group: "Dashboard", path: "/api/dashboard/workflow-health", description: "État de santé du workflow." },
  { method: "GET", group: "Dashboard", path: "/api/dashboard/workflow-timeline", description: "Timeline du workflow." },
  { method: "GET", group: "Dashboard", path: "/api/dashboard/operations-by-type", description: "Répartition des opérations par type." },
  { method: "GET", group: "Dashboard", path: "/api/dashboard/recent-activity", description: "Activité récente." },
  { method: "GET", group: "Dashboard", path: "/api/dashboard/insights", description: "Insights et tendances." },
  { method: "GET", group: "Dashboard", path: "/api/dashboard/full", description: "Dashboard complet avec toutes les métriques." },
  { method: "GET", group: "Emails", path: "/api/emails/", description: "Liste les emails ingérés par le système." },
  { method: "GET", group: "Analytics", path: "/api/analytics/", description: "Analytiques avancées.", notes: "Paramètres optionnels : ?time_range=7d&year=2026" },
  { method: "GET", group: "Logs", path: "/api/logs/workflow", description: "Liste paginée des logs d'exécution du workflow." },
  { method: "GET", group: "Logs", path: "/api/logs/workflow/nodes", description: "Liste des nœuds disponibles dans le workflow." },
  { method: "GET", group: "Logs", path: "/api/logs/workflow/ids", description: "Retourne les workflow IDs distincts avec leur dernier état." },
  { method: "GET", group: "Logs", path: "/api/logs/workflow/path/{workflow_id}", description: "Retourne le chemin d'exécution ordonné pour un workflow." },
  { method: "GET", group: "Logs", path: "/api/logs/workflow/raw", description: "Logs bruts sans pagination." },
  { method: "GET", group: "Logs", path: "/api/logs/workflow/export", description: "Export des logs (CSV/JSON)." },
  { method: "DELETE", group: "Logs", path: "/api/logs/workflow", description: "Vide tous les logs du workflow." },
  { method: "GET", group: "Settings", path: "/api/settings/profile", description: "Retourne le profil de l'utilisateur connecté." },
  { method: "PUT", group: "Settings", path: "/api/settings/profile", description: "Met à jour le profil." },
  { method: "PUT", group: "Settings", path: "/api/settings/password", description: "Change le mot de passe." },
  { method: "GET", group: "Settings", path: "/api/settings/email-config", description: "Retourne la configuration email." },
  { method: "PUT", group: "Settings", path: "/api/settings/email-config", description: "Met à jour la configuration email." },
  { method: "GET", group: "Settings", path: "/api/settings/preferences", description: "Retourne les préférences système." },
  { method: "PUT", group: "Settings", path: "/api/settings/preferences", description: "Met à jour les préférences." },
  { method: "GET", group: "Settings", path: "/api/settings/security", description: "Retourne les paramètres de sécurité." },
  { method: "POST", group: "Settings", path: "/api/settings/security/regenerate-key", description: "Régénère la clé API.", response: `{ "api_key": "snoc-xxx..." }` },
];

const GROUPS = [...new Set(ENDPOINTS.map((e) => e.group))];

// Monospace code block with a copy button (used for payloads and responses)
function CodeBlock({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="relative group">
      <pre className="text-[11px] font-mono leading-relaxed p-3 rounded-lg overflow-x-auto whitespace-pre-wrap" style={{ backgroundColor: "#1E1E2E", color: "#CDD6F4", border: "1px solid #45475A" }}>
        {code}
      </pre>
      <button onClick={() => { navigator.clipboard.writeText(code); setCopied(true); setTimeout(() => setCopied(false), 2000); }} className="absolute top-2 right-2 px-2 py-1 rounded text-[10px] font-medium opacity-0 group-hover:opacity-100 transition-opacity" style={{ backgroundColor: "#45475A", color: "#CDD6F4" }}>
        {copied ? "Copied" : "Copy"}
      </button>
    </div>
  );
}

// Expandable API documentation with search + group filter over the static ENDPOINTS list
function EndpointsSection() {
  const [show, setShow] = useState(false);
  const [search, setSearch] = useState("");
  const [groupFilter, setGroupFilter] = useState("All");
  const [expanded, setExpanded] = useState<string | null>(null);

  const filtered = ENDPOINTS.filter((e) => {
    const matchesSearch = !search || e.path.toLowerCase().includes(search.toLowerCase()) || e.group.toLowerCase().includes(search.toLowerCase()) || e.description.toLowerCase().includes(search.toLowerCase());
    const matchesGroup = groupFilter === "All" || e.group === groupFilter;
    return matchesSearch && matchesGroup;
  });

  return (
    <Card icon={List} title="API Documentation" description="Complete reference of all available endpoints">
      <button
        onClick={() => setShow(!show)}
        className="flex items-center gap-2 px-4 py-2.5 rounded-lg text-[13px] font-medium transition-all duration-200 cursor-pointer w-full"
        style={{ backgroundColor: "var(--input-bg)", color: "var(--text)" }}
      >
        <ChevronDown size={16} style={{ transform: show ? "rotate(180deg)" : "rotate(0deg)", transition: "transform 0.2s" }} />
        {show ? "Hide API documentation" : "Show API documentation"}
      </button>

      {show && (
        <div className="space-y-3">
          <div className="flex flex-col sm:flex-row gap-3 mb-5">
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search endpoints..."
              className="flex-1 rounded-lg px-4 py-2.5 text-[13px] outline-none"
              style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }}
            />
            <select
              value={groupFilter}
              onChange={(e) => setGroupFilter(e.target.value)}
              className="rounded-lg px-4 py-2.5 text-[13px] outline-none min-w-[140px]"
              style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }}
            >
              <option value="All">All groups</option>
              {GROUPS.map((g) => <option key={g} value={g}>{g}</option>)}
            </select>
          </div>
          <div className="space-y-2">
            {filtered.map((ep, i) => {
              const mstyle = METHOD_STYLES[ep.method] || { bg: "#F3F4F6", text: "#6B7280" };
              const key = `${ep.method}-${ep.path}`;
              const isExpanded = expanded === key;
              return (
                <div key={i} className="rounded-lg overflow-hidden" style={{ border: "1px solid var(--border)" }}>
                  <button
                    onClick={() => setExpanded(isExpanded ? null : key)}
                    className="w-full flex items-center gap-3 px-3 py-2.5 text-[13px] text-left cursor-pointer transition-colors hover:opacity-80"
                    style={{ backgroundColor: "var(--input-bg)" }}
                  >
                    <span className="w-16 shrink-0 text-center px-2 py-0.5 rounded text-[11px] font-bold uppercase" style={{ backgroundColor: mstyle.bg, color: mstyle.text }}>
                      {ep.method}
                    </span>
                    <span className="text-[11px] font-medium w-20 shrink-0" style={{ color: "var(--text-muted)" }}>{ep.group}</span>
                    <code className="font-mono text-[12px] flex-1 truncate" style={{ color: "var(--text)" }}>{ep.path}</code>
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" style={{ color: "var(--text-muted)", transform: isExpanded ? "rotate(180deg)" : "rotate(0deg)", transition: "transform 0.2s" }}><path d="m6 9 6 6 6-6" /></svg>
                  </button>
                  {isExpanded && (
                    <div className="px-3 pb-3 pt-2 space-y-2.5" style={{ backgroundColor: "var(--card)" }}>
                      <p className="text-[12px] leading-relaxed" style={{ color: "var(--text)" }}><span className="font-semibold">Description: </span>{ep.description}</p>
                      {ep.payload && <div><p className="text-[11px] font-semibold mb-1" style={{ color: "var(--text-muted)" }}>Payload (JSON):</p><CodeBlock code={ep.payload} /></div>}
                      {ep.response && <div><p className="text-[11px] font-semibold mb-1" style={{ color: "var(--text-muted)" }}>Response:</p><CodeBlock code={ep.response} /></div>}
                      {ep.notes && <p className="text-[11px] italic" style={{ color: "#D97706" }}>Note: {ep.notes}</p>}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
          <p className="text-[11px]" style={{ color: "var(--text-muted)" }}>Showing {filtered.length} / {ENDPOINTS.length} endpoints</p>
        </div>
      )}
    </Card>
  );
}
