import { useState, useRef, useEffect, useCallback } from "react";
import { Send, User, Loader2, Sparkles, ChevronDown, RefreshCw, Trash2, Bot } from "lucide-react";
import { sendChatMessage, type ChatMessage } from "../api/chat";
import { useChat } from "../context/ChatContext";
import agentLogo from "../assets/agent-logo.png";

const SUGGESTIONS = ["Combien de comptes POS ?", "KPIs du jour", "Opérations récentes", "Escalades en attente"];

// Relative timestamp: "À l'instant" under 1 min, minutes under 1 hour, else local time
function formatTime(iso?: string) {
  if (!iso) return "";
  try {
    const d = new Date(iso);
    const now = new Date();
    const diff = now.getTime() - d.getTime();
    if (diff < 60000) return "À l'instant";
    if (diff < 3600000) return `${Math.floor(diff / 60000)} min`;
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}

// Full-page chat UI ("Laprenti SNOC" assistant) sharing the same ChatContext state
// as the floating ChatPanel; streams answers from the /api/chat backend
export default function ChatPage() {
  // Shared chat state (messages, conversation id, streaming flag, welcome summary)
  // comes from ChatContext so the panel and the full page stay in sync
  const { messages, setMessages, conversationId, setConversationId, streaming, setStreaming, welcomeSummary } = useChat();
  const [input, setInput] = useState("");
  const [showScrollBtn, setShowScrollBtn] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const initialized = useRef(false);

  const scrollToBottom = useCallback((smooth = true) => {
    messagesEndRef.current?.scrollIntoView({ behavior: smooth ? "smooth" : "auto" });
  }, []);

  // Keep the newest message in view whenever the list changes
  useEffect(() => {
    scrollToBottom(true);
  }, [messages, scrollToBottom]);

  // Seed the conversation once with the welcome summary fetched by App.tsx from
  // /api/chat/welcome (or a default French greeting when it is missing)
  useEffect(() => {
    if (initialized.current) return;
    initialized.current = true;
    if (messages.length === 0) {
      if (welcomeSummary) {
        setMessages([{ role: "assistant", content: welcomeSummary, time: new Date().toISOString() }]);
      } else {
        setMessages([{ role: "assistant", content: "Bonjour ! Je suis Laprenti SNOC. Posez-moi des questions sur l'état du système, les comptes POS ou les opérations.", time: new Date().toISOString() }]);
      }
    }
  }, [welcomeSummary]);

  // Send a message: append the user bubble, stream tokens into a new empty assistant
  // bubble, and store the conversation id returned by the backend for follow-ups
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

  // Enter sends the message; Shift+Enter keeps newlines
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  // Show the jump-to-bottom button once the user scrolled up. The container is
  // horizontally inverted (negative scrollTop), hence the < -200 threshold
  const handleScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    setShowScrollBtn(el.scrollTop < -200);
  };

  // Clear the conversation and reset the conversation id (fresh thread on next send)
  const handleClear = () => {
    setMessages([]);
    setConversationId(null);
  };

  // True when two consecutive bubbles share the same role (used to hide duplicate avatars)
  const sameAsPrev = (i: number) => i > 0 && messages[i - 1].role === messages[i].role;

  return (
    <div
      className="rounded-2xl overflow-hidden flex flex-col"
      style={{
        backgroundColor: "var(--card)",
        border: "1px solid var(--border)",
        height: "calc(100vh - 160px)",
        minHeight: "500px",
        boxShadow: "0 4px 20px rgba(0,0,0,0.06)",
      }}
    >
      <div
        className="flex items-center justify-between px-5 py-4 shrink-0 relative overflow-hidden"
        style={{ background: "linear-gradient(145deg, #C60000, #8B0000)", color: "#fff" }}
      >
        <div className="absolute inset-0 opacity-10" style={{ backgroundImage: "radial-gradient(circle at 30% 50%, rgba(255,255,255,0.3) 0%, transparent 50%)" }} />
        <div className="flex items-center gap-3 relative z-10">
          <div className="size-10 rounded-full overflow-hidden border-2 border-white/30 shadow-lg shrink-0 flex items-center justify-center bg-white/10">
            <img src={agentLogo} alt="Agent" className="size-full object-cover" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-semibold text-[16px] tracking-wide">Laprenti SNOC</span>
              <span className="px-1.5 py-0.5 rounded text-[9px] font-bold uppercase tracking-wider bg-white/20">Beta</span>
            </div>
            <div className="flex items-center gap-1.5 mt-0.5">
              <span className="size-1.5 rounded-full bg-green-300 animate-pulse" />
              <span className="text-[11px] opacity-80">En ligne • posez une question en français, anglais ou arabe</span>
            </div>
          </div>
        </div>
        <button
          onClick={handleClear}
          className="size-8 rounded-lg flex items-center justify-center cursor-pointer transition-all hover:bg-white/15 active:bg-white/10 relative z-10"
          title="Effacer la conversation"
        >
          <Trash2 size={15} />
        </button>
      </div>

      <div
        ref={scrollRef}
        onScroll={handleScroll}
        className="flex-1 overflow-y-auto scroll-smooth"
        style={{ backgroundColor: "var(--bg)" }}
      >
        {/* Empty state: brand intro and clickable suggestion chips */}
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center px-8 space-y-4">
            <div className="size-20 rounded-full flex items-center justify-center" style={{ backgroundColor: "var(--input-bg)" }}>
              <Bot size={36} style={{ color: "var(--text-muted)" }} />
            </div>
            <div>
              <p className="text-[18px] font-semibold" style={{ color: "var(--text)" }}>Laprenti SNOC</p>
              <p className="text-[13px] mt-1.5 max-w-sm" style={{ color: "var(--text-muted)" }}>
                Posez-moi des questions sur les comptes POS, les KPIs, les opérations récentes ou les escalades en attente.
              </p>
            </div>
            <div className="flex flex-wrap justify-center gap-2 pt-2 max-w-md">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => handleSend(s)}
                  className="text-[12px] font-medium px-4 py-2 rounded-full transition-all cursor-pointer hover:scale-105 active:scale-95"
                  style={{ backgroundColor: "var(--input-bg)", color: "var(--text-muted)", border: "1px solid var(--border)" }}
                  onMouseEnter={(e) => { e.currentTarget.style.borderColor = "#C6000066"; e.currentTarget.style.color = "#C60000"; }}
                  onMouseLeave={(e) => { e.currentTarget.style.borderColor = "var(--border)"; e.currentTarget.style.color = "var(--text-muted)"; }}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="px-5 py-4 space-y-1 max-w-4xl mx-auto">
            {/* Message list: typing indicator while streaming, avatars per role,
                timestamps between role changes */}
            {messages.map((msg, i) => {
              const isLoading = msg.role === "assistant" && !msg.content && streaming && i === messages.length - 1;
              const showAvatar = msg.role === "assistant" && (!sameAsPrev(i) || i === 0);
              const showTime = i === messages.length - 1 || (messages[i + 1]?.role !== msg.role);

              return (
                <div key={i}>
                  <div
                    className={`flex gap-3 items-start py-2 animate-fade-in ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                    style={{ animationDuration: "0.25s" }}
                  >
                    {showAvatar && (
                      <div className="size-8 rounded-full overflow-hidden shrink-0 mt-0.5 shadow-sm border-2" style={{ borderColor: "#C6000022" }}>
                        <img src={agentLogo} alt="Agent" className="size-full object-cover" />
                      </div>
                    )}
                    {!showAvatar && msg.role === "assistant" && !isLoading && <div className="size-8 shrink-0" />}

                    <div
                      className={`max-w-[80%] text-[14px] leading-relaxed whitespace-pre-wrap ${
                        msg.role === "user" ? "rounded-2xl rounded-br-md px-4 py-3" : "rounded-2xl rounded-bl-md px-4 py-3"
                      }`}
                      style={
                        msg.role === "user"
                          ? { background: "linear-gradient(145deg, #C60000, #A00000)", color: "#fff", boxShadow: "0 2px 8px rgba(198,0,0,0.2)" }
                          : { backgroundColor: "var(--input-bg)", color: "var(--text)", boxShadow: "0 1px 3px rgba(0,0,0,0.04)" }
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
                      <div className="size-8 rounded-full flex items-center justify-center shrink-0 mt-0.5 shadow-sm" style={{ background: "linear-gradient(145deg, #C60000, #A00000)" }}>
                        <User size={16} color="#fff" />
                      </div>
                    )}
                  </div>
                  {showTime && msg.time && (
                    <div className={`flex mt-0.5 mb-1.5 ${msg.role === "user" ? "justify-end mr-10" : "justify-start ml-10"}`}>
                      <span className="text-[10px] uppercase tracking-wider opacity-40" style={{ color: "var(--text-muted)" }}>{formatTime(msg.time)}</span>
                    </div>
                  )}
                </div>
              );
            })}
            <div ref={messagesEndRef} />
          </div>
        )}

        {/* Floating jump-to-bottom button, shown after scrolling up */}
        {showScrollBtn && messages.length > 0 && (
          <button
            onClick={() => scrollToBottom(true)}
            className="sticky bottom-4 left-1/2 -translate-x-1/2 size-9 rounded-full shadow-lg flex items-center justify-center z-10 cursor-pointer transition-all hover:scale-105 mx-auto"
            style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)", color: "var(--text-muted)" }}
          >
            <ChevronDown size={18} />
          </button>
        )}
      </div>

      <div
        className="flex items-center gap-3 p-4 shrink-0"
        style={{ borderTop: "1px solid var(--border)", backgroundColor: "var(--card)" }}
      >
        <div className="flex-1 relative">
          <input
            ref={inputRef}
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Posez une question..."
            disabled={streaming}
            className="w-full rounded-xl px-4 py-3 text-[14px] outline-none transition-all disabled:opacity-50"
            style={{ color: "var(--text)", backgroundColor: "var(--input-bg)", border: "1px solid var(--border)" }}
            onFocus={(e) => { e.currentTarget.style.borderColor = "#C6000066"; e.currentTarget.style.boxShadow = "0 0 0 3px rgba(198,0,0,0.08)"; }}
            onBlur={(e) => { e.currentTarget.style.borderColor = "var(--border)"; e.currentTarget.style.boxShadow = "none"; }}
          />
        </div>
        <button
          onClick={() => handleSend()}
          disabled={!input.trim() || streaming}
          className="size-11 rounded-xl flex items-center justify-center shrink-0 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed transition-all duration-200 hover:scale-105 active:scale-95"
          style={{ background: "linear-gradient(145deg, #C60000, #A00000)", color: "#fff", boxShadow: input.trim() ? "0 2px 8px rgba(198,0,0,0.3)" : "none" }}
        >
          {streaming ? <Loader2 size={18} className="animate-spin" /> : <Send size={18} />}
        </button>
      </div>
    </div>
  );
}