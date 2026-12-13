// Chat API: sends a user message to the AI chatbot and consumes the
// Server-Sent-Events (SSE) response stream, forwarding tokens as they arrive.
import { apiClient } from "./client";

// One event payload sent by the backend over the SSE stream.
export interface ChatResponse {
  conversation_id?: string;
  token?: string;
  error?: string;
}

// A single chat message exchanged between the user and the assistant.
export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  time?: string;
}

// Sends `message` to /api/chat/ via fetch (raw streaming, not axios) and
// parses the SSE "data:" lines. Callbacks: onToken per token chunk,
// onDone at stream end, onError on failure, onConversationId when the
// backend first assigns the conversation.
export async function sendChatMessage(
  message: string,
  conversationId: string | null,
  onToken: (token: string) => void,
  onDone: () => void,
  onError: (error: string) => void,
  onConversationId: (id: string) => void,
): Promise<void> {
  const baseURL = apiClient.defaults.baseURL || "";
  const token = localStorage.getItem("snoc_token");

  try {
    // Raw fetch is used because axios cannot consume a streaming response body.
    const response = await fetch(`${baseURL}/api/chat/`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ message, conversation_id: conversationId }),
    });

    const reader = response.body?.getReader();
    if (!reader) {
      onError("No response stream");
      return;
    }

    const decoder = new TextDecoder();
    let buffer = "";

    // Read the stream chunk by chunk; a chunk may contain multiple "data:"
    // lines or a partial line, so keep the leftover in the buffer.
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        // SSE format: "data: <json>"; anything else (comments, events) is skipped.
        if (!line.startsWith("data: ")) continue;
        const data = line.slice(6).trim();
        // End-of-stream sentinel emitted by the backend.
        if (data === "[DONE]") {
          onDone();
          return;
        }
        try {
          const parsed: ChatResponse = JSON.parse(data);
          if (parsed.conversation_id) {
            onConversationId(parsed.conversation_id);
          }
          if (parsed.token) {
            onToken(parsed.token);
          }
          if (parsed.error) {
            onError(parsed.error);
          }
        } catch {
          // skip malformed JSON
        }
      }
    }
    onDone();
  } catch (err: any) {
    onError(err?.message || "Network error");
  }
}
