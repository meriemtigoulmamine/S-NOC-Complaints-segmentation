import { useState, useRef, useEffect, useCallback } from "react";
import { X, Send, User, Loader2, AlertTriangle, TrendingDown, AlertCircle, Lock, Sparkles, ChevronDown } from "lucide-react";
import { sendChatMessage, type ChatMessage } from "../api/chat";
import { useChat } from "../context/ChatContext";
import agentLogo from "../assets/agent-logo.png";

// Icon components per event icon name; the rendered event messages actually use
// emoji markers from EVENT_ICONS_MAP instead of these components
const EVENT_ICONS: Record<string, typeof AlertTriangle> = {
  "alert-triangle": AlertTriangle,
  "trending-down": TrendingDown,
  "alert-circle": AlertCircle,
  lock: Lock,
};

// Visual styles (background/border/text vars) per event severity level
const EVENT_STYLES: Record<string, { bg: string; border: string; icon: string }> = {
  alert: { bg: "var(--badge-locked-bg)", border: "var(--badge-locked-dot)", icon: "var(--badge-locked-text)" },
  warning: { bg: "var(--badge-pending-bg)", border: "var(--badge-pending-dot)", icon: "var(--badge-pending-text)" },
  info: { bg: "var(--badge-unlocked-bg)", border: "var(--badge-unlocked-dot)", icon: "var(--badge-unlocked-text)" },
};

const SUGGESTIONS = ["Combien de comptes POS ?", "KPIs du jour", "Opérations récentes", "Escalades en attente"];

// Compact HH:MM timestamp for chat bubbles
function formatTime(iso?: string) {
  if (!iso) return "";
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}

// Floating chat bubble (bottom-right, rendered on every page except /chatbot) wired
// to the /api/chat backend; also surfaces proactive alert events via the event stream
// (unread badge, auto-open, and event messages styled by severity)
export function ChatPanel() {
  // Shared chat state from ChatContext (same store as the full ChatPage)
  const { unreadCount, events, clearUnread, welcomeSummary, setWelcomeSummary, messages, setMessages, conversationId, setConversationId, streaming, setStreaming } = useChat();
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [showScrollBtn, setShowScrollBtn] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const initialized = useRef(false);

  const scrollToBottom = useCallback((smooth = true) => {
    messagesEndRef.current?.scrollIntoView({ behavior: smooth ? "smooth" : "auto" });
  }, []);

  useEffect(() => {
    scrollToBottom(true);
  }, [messages, scrollToBottom]);

  // Focus the input and clear the unread badge whenever the panel opens
  useEffect(() => {
    if (open) {
      inputRef.current?.focus();
      clearUnread();
    }
  }, [open, clearUnread]);

  // Seed the conversation once with the welcome summary (or a default greeting)
  useEffect(() => {
    if (initialized.current) return;
    initialized.current = true;
    if (messages.length === 0) {
      if (welcomeSummary) {
        setMessages([{ role: "assistant", content: welcomeSummary }]);
      } else {
        setMessages([{ role: "assistant", content: "Bonjour ! Je suis Laprenti SNOC. Posez-moi des questions sur l'état du système, les comptes POS ou les opérations." }]);
      }
    }
  }, [welcomeSummary]);

  // Proactive alerts: auto-open the panel when a new event arrives while closed, and
  // append the most recent event as a styled assistant message when open
  useEffect(() => {
    if (events.length > 0 && !open) {
      setOpen(true);
    }
    if (events.length > 0 && open) {
      const lastEvent = events[0];
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `${EVENT_ICONS_MAP[lastEvent.icon] || "📢"} **${lastEvent.title}**\n\n${lastEvent.message}`,
        },
      ]);
    }
  }, [events]);

  // Same streaming send flow as ChatPage — tokens accumulate in the last assistant bubble
  const handleSend = async (textOverride?: string) => {
    const text = (textOverride || input).trim();
    if (!text || streaming) return;
    setInput("");

    setMessages((prev) => [...prev, { role: "user", content: text, time: new Date().toISOString() }]);
    setStreaming(true);

    let currentConvId = conversationId;
    let assistantContent = "";

    setMessages((prev) => [...prev, { role: "assistant", content: "" }]);

    await sendChatMessage(
      text,
      currentConvId,
      (token) => {
        assistantContent += token;
        setMessages((prev) => {
          const copy = [...prev];
          copy[copy.length - 1] = { role: "assistant", content: assistantContent, time: new Date().toISOString() };
          return copy;
        });
      },
      () => {
        setStreaming(false);
      },
      (error) => {
        setMessages((prev) => {
          const copy = [...prev];
          copy[copy.length - 1] = { role: "assistant", content: `❌ ${error}` };
          return copy;
        });
        setStreaming(false);
      },
      (id) => {
        currentConvId = id;
        setConversationId(id);
      },
    );
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    setShowScrollBtn(el.scrollTop < -200);
  };

  const sameAsPrev = (i: number) => i > 0 && messages[i - 1].role === messages[i].role;

  return (
    <>
      {!open && (
        <button
          onClick={() => setOpen(true)}
          className="fixed bottom-6 right-6 z-50 size-14 rounded-full flex items-center justify-center shadow-2xl cursor-pointer transition-all duration-300 hover:scale-110 hover:shadow-[#C6000040_0_8px_30px] active:scale-95"
          style={{ background: "linear-gradient(145deg, #C60000, #8B0000)", color: "#fff" }}
        >
          <div className="size-full rounded-full overflow-hidden flex items-center justify-center p-[3px] bg-white/20">
            <img src={agentLogo} alt="Agent" className="size-full rounded-full object-cover" />
          </div>
          {unreadCount > 0 && (
            <span
              className="absolute -top-1 -right-1 size-5 rounded-full flex items-center justify-center text-[10px] font-bold"
              style={{ backgroundColor: "#FCD34D", color: "#92400E" }}
            >
              {unreadCount > 9 ? "9+" : unreadCount}
            </span>
          )}
        </button>
      )}

      {open && (
        <div
          className="fixed bottom-6 right-6 z-50 w-[400px] max-w-[calc(100vw-32px)] rounded-2xl shadow-2xl overflow-hidden flex flex-col animate-slide-up"
          style={{
            backgroundColor: "var(--card)",
            border: "1px solid var(--border)",
            height: "600px",
            maxHeight: "calc(100vh - 120px)",
            backdropFilter: "blur(20px)",
          }}
        >
          <div
            className="flex items-center justify-between px-4 py-3.5 shrink-0 relative overflow-hidden"
            style={{ background: "linear-gradient(145deg, #C60000, #8B0000)", color: "#fff" }}
          >
            <div className="absolute inset-0 opacity-10" style={{ backgroundImage: "radial-gradient(circle at 20% 50%, rgba(255,255,255,0.3) 0%, transparent 50%)" }} />
            <div className="flex items-center gap-3 relative z-10">
              <div className="size-9 rounded-full overflow-hidden border-2 border-white/30 shadow-lg shrink-0 flex items-center justify-center bg-white/10">
                <img src={agentLogo} alt="Agent" className="size-full object-cover" />
              </div>
              <div>
                <div className="flex items-center gap-1.5">
                  <span className="font-semibold text-[15px] tracking-wide">Laprenti SNOC</span>
                  <Sparkles size={13} className="opacity-70" />
                </div>
                <div className="flex items-center gap-1.5 mt-0.5">
                  <span className={`size-1.5 rounded-full ${streaming ? "bg-yellow-300" : "bg-green-300"} animate-pulse`} />
                  <span className="text-[10px] opacity-80">{streaming ? "Réflexion..." : "En ligne"}</span>
                </div>
              </div>
            </div>
            <button onClick={() => setOpen(false)} className="size-8 rounded-lg flex items-center justify-center cursor-pointer transition-all hover:bg-white/20 active:bg-white/10 relative z-10">
              <X size={16} />
            </button>
          </div>

          <div
            ref={scrollRef}
            onScroll={handleScroll}
            className="flex-1 overflow-y-auto px-4 py-4 space-y-1 scroll-smooth"
            style={{ backgroundColor: "var(--bg)" }}
          >
            {messages.length === 0 ? (
              <div className="flex flex-col items-center justify-center h-full text-center px-6 space-y-3">
                <div className="size-16 rounded-2xl flex items-center justify-center" style={{ backgroundColor: "var(--input-bg)" }}>
                  <Sparkles size={28} style={{ color: "var(--text-muted)" }} />
                </div>
                <div>
                  <p className="text-[14px] font-semibold" style={{ color: "var(--text)" }}>Posez une question</p>
                  <p className="text-[12px] mt-1" style={{ color: "var(--text-muted)" }}>Statistiques, comptes POS, opérations, escalades...</p>
                </div>
              </div>
            ) : (
              messages.map((msg, i) => {
                // Event messages are formatted as "**title**\n\nbody" and get a styled
                // severity box (alert = 🔴, warning = 🟡, else info)
                const isEvent = msg.content.startsWith("**") && msg.content.includes("**\n\n");
                const eventType = isEvent ? (msg.content.includes("🔴") ? "alert" : msg.content.includes("🟡") ? "warning" : "info") : null;
                const isLoading = msg.role === "assistant" && !msg.content && streaming && i === messages.length - 1;
                const showAvatar = msg.role === "assistant" && !eventType && (!sameAsPrev(i) || i === 0);
                const showTime = i === messages.length - 1 || (messages[i + 1]?.role !== msg.role);

                return (
                  <div key={i}>
                    <div
                      className={`flex gap-2.5 items-end animate-fade-in ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                      style={{ animationDuration: "0.25s" }}
                    >
                      {showAvatar && (
                        <div className="size-7 rounded-full overflow-hidden shrink-0 shadow-sm border-2" style={{ borderColor: "#C6000022" }}>
                          <img src={agentLogo} alt="Agent" className="size-full object-cover" />
                        </div>
                      )}
                      {!showAvatar && msg.role === "assistant" && !eventType && <div className="size-7 shrink-0" />}

                      <div
                        className={`max-w-[82%] text-[13px] leading-relaxed whitespace-pre-wrap ${
                          eventType ? "rounded-xl px-3.5 py-2.5" : msg.role === "user" ? "rounded-2xl rounded-br-md px-3.5 py-2.5" : "rounded-2xl rounded-bl-md px-3.5 py-2.5"
                        }`}
                        style={
                          eventType
                            ? { backgroundColor: EVENT_STYLES[eventType]?.bg || "var(--input-bg)", border: `1px solid ${EVENT_STYLES[eventType]?.border || "var(--border)"}`, color: "var(--text)" }
                            : msg.role === "user"
                              ? { background: "linear-gradient(145deg, #C60000, #A00000)", color: "#fff", boxShadow: "0 2px 8px rgba(198,0,0,0.2)" }
                              : { backgroundColor: "var(--input-bg)", color: "var(--text)", boxShadow: "0 1px 3px rgba(0,0,0,0.06)" }
                        }
                      >
                        {isLoading ? (
                          <div className="flex items-center gap-1.5 py-2 px-1">
                            <span className="size-2 rounded-full bg-current opacity-40 animate-bounce" style={{ animationDelay: "0ms" }} />
                            <span className="size-2 rounded-full bg-current opacity-40 animate-bounce" style={{ animationDelay: "150ms" }} />
                            <span className="size-2 rounded-full bg-current opacity-40 animate-bounce" style={{ animationDelay: "300ms" }} />
                          </div>
                        ) : (
                          msg.content
                        )}
                      </div>

                      {msg.role === "user" && (
                        <div className="size-7 rounded-full flex items-center justify-center shrink-0 mb-0.5 shadow-sm" style={{ background: "linear-gradient(145deg, #C60000, #A00000)" }}>
                          <User size={14} color="#fff" />
                        </div>
                      )}
                    </div>
                    {showTime && msg.time && (
                      <div className={`flex mt-0.5 mb-1.5 ${msg.role === "user" ? "justify-end mr-9" : "justify-start ml-9"}`}>
                        <span className="text-[9px] uppercase tracking-wider opacity-40" style={{ color: "var(--text-muted)" }}>{formatTime(msg.time)}</span>
                      </div>
                    )}
                  </div>
                );
              })
            )}
            <div ref={messagesEndRef} />
          </div>

          {showScrollBtn && (
            <button
              onClick={() => scrollToBottom(true)}
              className="absolute bottom-16 left-1/2 -translate-x-1/2 size-8 rounded-full shadow-lg flex items-center justify-center z-10 cursor-pointer transition-all hover:scale-105"
              style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)", color: "var(--text-muted)" }}
            >
              <ChevronDown size={16} />
            </button>
          )}

          {/* Suggestion chips, visible early in the conversation */}
          {messages.filter(m => m.role === "user").length <= 2 && !streaming && (
            <div className="flex gap-1.5 px-3 pb-1 overflow-x-auto shrink-0" style={{ backgroundColor: "var(--bg)" }}>
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => handleSend(s)}
                  className="shrink-0 text-[11px] font-medium px-3 py-1.5 rounded-full transition-all cursor-pointer hover:scale-105 active:scale-95 whitespace-nowrap"
                  style={{ backgroundColor: "var(--input-bg)", color: "var(--text-muted)", border: "1px solid var(--border)" }}
                  onMouseEnter={(e) => { e.currentTarget.style.borderColor = "#C6000066"; e.currentTarget.style.color = "#C60000"; }}
                  onMouseLeave={(e) => { e.currentTarget.style.borderColor = "var(--border)"; e.currentTarget.style.color = "var(--text-muted)"; }}
                >
                  {s}
                </button>
              ))}
            </div>
          )}

          <div className="flex items-center gap-2 p-3 shrink-0" style={{ borderTop: "1px solid var(--border)", backgroundColor: "var(--card)" }}>
            <div className="flex-1 relative">
              <input
                ref={inputRef}
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Posez une question..."
                disabled={streaming}
                className="w-full rounded-xl px-4 py-2.5 text-[13px] outline-none transition-all disabled:opacity-50"
                style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }}
                onFocus={(e) => { e.currentTarget.style.borderColor = "#C6000066"; e.currentTarget.style.boxShadow = "0 0 0 3px rgba(198,0,0,0.08)"; }}
                onBlur={(e) => { e.currentTarget.style.borderColor = "var(--border)"; e.currentTarget.style.boxShadow = "none"; }}
              />
            </div>
            <button
              onClick={() => handleSend()}
              disabled={!input.trim() || streaming}
              className="size-10 rounded-xl flex items-center justify-center shrink-0 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed transition-all duration-200 hover:scale-105 active:scale-95"
              style={{ background: "linear-gradient(145deg, #C60000, #A00000)", color: "#fff", boxShadow: input.trim() ? "0 2px 8px rgba(198,0,0,0.3)" : "none" }}
            >
              {streaming ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />}
            </button>
          </div>
        </div>
      )}
    </>
  );
}

// Maps backend event icon names to the emoji prefix used inside event messages
const EVENT_ICONS_MAP: Record<string, string> = {
  "alert-triangle": "🔴",
  "trending-down": "📉",
  "alert-circle": "🟡",
  lock: "🔒",
};