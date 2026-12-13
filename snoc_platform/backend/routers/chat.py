"""
Chat endpoints: LLM chat via SSE streaming, a welcome summary endpoint,
and a live event stream (SSE) fed by the proactive engine.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from database import get_db
from models import User
from schemas import ChatRequest
from workflow.chat.chat_service import chat_stream
from workflow.chat.proactive_engine import register_user, unregister_user, generate_welcome_summary, analyze

router = APIRouter(prefix="/api/chat", tags=["chat"])


def get_current_user() -> User:
    # Hardcoded actor for now (the real identity comes from AuthMiddleware state)
    return User(email="admin@snoc.dz", name="Admin SNOC", role="admin")


@router.post("/")
async def chat(req: ChatRequest):
    # Stream the LLM answer token-by-token as server-sent events
    return StreamingResponse(
        chat_stream(req.message, req.conversation_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/welcome")
def welcome(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    # Greeting + KPIs summary; falls back to a plain greeting if the summary fails
    try:
        summary = generate_welcome_summary(db, user.name)
    except Exception as e:
        summary = f"Bonjour {user.name} ! Bienvenue sur SNOC."
    # Proactive alert events; empty list on failure
    try:
        events = analyze(db)
    except Exception:
        events = []
    return {"summary": summary, "events": events, "conversation_id": ""}


@router.get("/stream")
async def stream(user: User = Depends(get_current_user)):
    # Long-lived SSE connection: registers the user, then forwards proactive
    # events pushed to their queue until the client disconnects
    queue = register_user(str(user.id))

    async def event_generator():
        try:
            while True:
                event = await queue.get()
                yield "data: " + json.dumps(event) + "\n\n"
        finally:
            unregister_user(str(user.id))

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
