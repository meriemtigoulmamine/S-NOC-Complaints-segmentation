// Chat context: global state for the chatbot assistant and its proactive
// notifications. It opens a Server-Sent Events (SSE) stream to /api/chat/stream
// (with the JWT from localStorage as Authorization header) and keeps the last
// 20 proactive events plus a running unread counter for the notification bell.
import { createContext, useContext, useState, useEffect, useRef, type ReactNode } from "react";
import { apiClient } from "../api/client";
import type { ChatMessage } from "../api/chat";

// A proactive event pushed by the backend (alert/warning/info) that appears
// in the notification panel without any user action.
export interface ProactiveEvent {
  type: "alert" | "warning" | "info";
  icon: string;
  title: string;
  message: string;
  time: string;
}

// Value exposed to consumers through the useChat() hook.
interface ChatContextValue {
  unreadCount: number;
  events: ProactiveEvent[];
  clearUnread: () => void;
  welcomeSummary: string | null;
  setWelcomeSummary: (s: string | null) => void;
  messages: ChatMessage[];
  setMessages: (m: ChatMessage[] | ((prev: ChatMessage[]) => ChatMessage[])) => void;
  conversationId: string | null;
  setConversationId: (id: string | null) => void;
  streaming: boolean;
  setStreaming: (s: boolean) => void;
}

const ChatContext = createContext<ChatContextValue>({
  unreadCount: 0,
  events: [],
  clearUnread: () => {},
  welcomeSummary: null,
  setWelcomeSummary: () => {},
  messages: [],
  setMessages: () => {},
  conversationId: null,
  setConversationId: () => {},
  streaming: false,
  setStreaming: () => {},
});

export function ChatProvider({ children }: { children: ReactNode }) {
  const [unreadCount, setUnreadCount] = useState(0);
  const [events, setEvents] = useState<ProactiveEvent[]>([]);
  const [welcomeSummary, setWelcomeSummary] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [streaming, setStreaming] = useState(false);
  const eventSourceRef = useRef<EventSource | null>(null);
  // Mirrors unreadCount inside callbacks so the SSE handler can increment
  // it without stale-closure issues.
  const lastCountRef = useRef(0);

  // Reset both the ref and the state when the user opens the notification panel.
  const clearUnread = () => {
    lastCountRef.current = 0;
    setUnreadCount(0);
  };

  // Open the SSE stream once on mount; closed again on unmount.
  useEffect(() => {
    const baseURL = apiClient.defaults.baseURL || "";
    const token = localStorage.getItem("snoc_token");
    // Without a token there is nothing to authenticate, so skip the stream.
    if (!token) return;

    const url = `${baseURL}/api/chat/stream`;
    // EventSource does not officially support headers in all browsers; the
    // token is passed via the options object (cast as any) where supported.
    const es = new EventSource(url, {
      headers: { Authorization: `Bearer ${token}` } as any,
    });

    // Each SSE message is a JSON proactive event: prepend it to the list,
    // keep only the 20 most recent, and bump the unread counter.
    es.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        setEvents((prev) => [data, ...prev].slice(0, 20));
        lastCountRef.current += 1;
        setUnreadCount(lastCountRef.current);
      } catch {
        // ignore
      }
    };

    es.onerror = () => {
      // will reconnect automatically
    };

    eventSourceRef.current = es;

    return () => {
      es.close();
    };
  }, []);

  return (
    <ChatContext.Provider value={{
      unreadCount, events, clearUnread,
      welcomeSummary, setWelcomeSummary,
      messages, setMessages,
      conversationId, setConversationId,
      streaming, setStreaming,
    }}>
      {children}
    </ChatContext.Provider>
  );
}

// Hook with a default context value, so no throw when used outside provider.
export const useChat = () => useContext(ChatContext);
