"""
Chat service layer: SSE streaming of assistant replies over the chat graph,
with conversation persistence (lazy DB writes, best-effort).
"""

from __future__ import annotations

import json
import uuid
from typing import AsyncGenerator

from workflow.chat.chat_graph import get_chat_graph
from workflow.chat.models import ChatConversation as ChatConversationModel, ChatMessage as ChatMessageModel


def _save_message(conversation_id: str, role: str, content: str):
    # Best-effort persistence: imports are lazy and all exceptions are swallowed.
    try:
        from workflow.chat.database import SessionLocal
        from datetime import datetime, timezone
        db = SessionLocal()
        try:
            # Create the conversation row on first message if it does not exist yet.
            existing = db.query(ChatConversationModel).filter(
                ChatConversationModel.id == conversation_id
            ).first()
            if not existing:
                db.add(ChatConversationModel(id=conversation_id, created_at=datetime.now(timezone.utc)))
            db.add(ChatMessageModel(
                conversation_id=conversation_id,
                role=role,
                content=content,
            ))
            db.commit()
        finally:
            db.close()
    except Exception:
        pass


def _load_history(conversation_id: str | None) -> list[dict]:
    # Replays the stored messages in chronological order as Gemini-style history parts.
    if not conversation_id:
        return []
    try:
        from workflow.chat.database import SessionLocal
        db = SessionLocal()
        try:
            msgs = db.query(ChatMessageModel).filter(
                ChatMessageModel.conversation_id == conversation_id
            ).order_by(ChatMessageModel.created_at.asc()).all()
            history = []
            for m in msgs:
                history.append({
                    "role": "user" if m.role == "user" else "model",
                    "parts": [{"text": m.content}],
                })
            return history
        finally:
            db.close()
    except Exception:
        return []


async def chat_stream(message: str, conversation_id: str | None) -> AsyncGenerator[str, None]:
    # Server-Sent Events stream: the first event tells the frontend the conversation id
    # (a fresh UUID is generated when the client starts a new conversation).
    if not conversation_id:
        conversation_id = str(uuid.uuid4())
    yield "data: " + json.dumps({"conversation_id": conversation_id}) + "\n\n"

    graph = get_chat_graph()
    # Load prior conversation and append the new user message before invoking the graph.
    history = _load_history(conversation_id)
    history.append({"role": "user", "parts": [{"text": message}]})

    result = await graph.ainvoke(
        {
            "conversation_id": conversation_id,
            "history": history,
            "response_text": "",
            "pending_function_calls": [],
            "turn_count": 0,
            "done": False,
            "error": None,
        },
    )

    response_text = result.get("response_text", "")
    error = result.get("error")

    if error:
        yield "data: " + json.dumps({"error": f"Erreur: {error}"}) + "\n\n"
    elif response_text:
        # Emit the answer as ~80-character word chunks so the frontend can stream tokens.
        words = response_text.split(" ")
        chunks = []
        current = ""
        for w in words:
            if len(current) + len(w) + 1 > 80 and current:
                chunks.append(current)
                current = w
            else:
                current = (current + " " + w).strip()
        if current:
            chunks.append(current)
        for chunk in chunks:
            yield "data: " + json.dumps({"token": chunk}) + "\n\n"

        # Persist the exchange only after a successful answer.
        _save_message(conversation_id, "user", message)
        _save_message(conversation_id, "assistant", response_text)
    else:
        yield "data: " + json.dumps({"error": "Aucune réponse générée"}) + "\n\n"

    # Standard SSE termination marker.
    yield "data: [DONE]\n\n"
