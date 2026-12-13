"""
Chat ReAct nodes: LLM call (local LLM first, then Gemini, then rule-based fallback),
tool execution, and the loop-termination router.
"""

from __future__ import annotations

import json
import httpx

from google import genai
from google.genai import types as genai_types
from openai import OpenAI

from workflow.chat.chat_state import ChatState
from workflow.chat.database import SessionLocal
from workflow.chat.snoc_service import get_account_stats, get_kpis, get_recent_operations, get_escalations
from workflow.config.settings import GEMINI_API_KEY, LOCAL_LLM_URL, LOCAL_LLM_API_KEY, LOCAL_LLM_MODEL

# Cap on the number of LLM turns per conversation to bound cost and latency.
MAX_TURNS = 5

# French system prompt for the assistant persona ("Laprenti") with access to SNOC tools.
SYSTEM_PROMPT = "Tu es Laprenti, un assistant IA. Ton nom est \"Laprenti\". Réponds à toutes les questions de l'utilisateur. Tu as accès à des outils SNOC, utilise-les quand la question est liée à SNOC."


def _is_arabic(text: str) -> bool:
    # True if the text contains any character from the Arabic (or Arabic supplement/extended) Unicode blocks.
    return any("\u0600" <= c <= "\u06FF" or "\u0750" <= c <= "\u077F" or "\u08A0" <= c <= "\u08FF" for c in text)


# Deterministic keyword-based fallback used when no LLM is reachable;
# guesses the intent (stats, operations, escalations, greeting, thanks) and replies in French/Arabic/English.
def _fallback_response(message: str) -> str:
    msg_lower = message.lower()
    is_ar = _is_arabic(message)
    is_en = any(k in msg_lower for k in ["how", "what", "tell", "show", "stats", "kpi", "account", "operation", "hello", "hi", "help"])

    has_stats = any(k in msg_lower for k in [
        "statistique", "combien de", "kpi", "compte pos",
        "stats", "how many compte", "statistics",
        "résumé snoc", "récap", "synthèse", "rapport d",
        "quoi de neuf",
        "إحصاء", "إحصائيات", "كم عدد", "تقرير", "ما الجديد",
        "verrouillé", "مقفل", "bloqué",
    ])
    has_ops = any(k in msg_lower for k in ["operation", "activité", "récent", "log", "recent", "activity", "عمليات", "أخير", "نشاط"])
    has_esc = any(k in msg_lower for k in ["escalade", "pending", "attente", "escalation", "معلقة", "انتظار"])
    has_greet = any(k in msg_lower for k in ["bonjour", "salut", "hello", "hi", "مرحبا", "السلام", "اهلا"])
    has_thanks = any(k in msg_lower for k in ["merci", "thanks", "thank", "شكرا"])

    db = SessionLocal()
    try:
        # DB-backed branches swallow exceptions and degrade to the generic reply below.
        if has_stats:
            stats = get_account_stats(db)
            kpis = get_kpis(db)
            if is_ar:
                return (f"إليك حالة منصة SNOC حالياً:\n\n**حسابات نقاط البيع:** {stats['total']} إجمالي ({stats['unlocked']} نشط، {stats['locked']} مقفل)\n**مؤشرات اليوم:**\n- رسائل البريد الإلكتروني المعالجة: {kpis['emails_today']}\n- معدل نجاح الذكاء الاصطناعي: {kpis['ai_success_rate']}%\n- العمليات: {kpis['operations_today']}\n- طلبات التصعيد المعلقة: {kpis['pending_escalations']}")
            elif is_en:
                return (f"Here's the current SNOC platform status:\n\n**POS Accounts:** {stats['total']} total ({stats['unlocked']} active, {stats['locked']} locked)\n**Today's KPIs:**\n- Emails processed: {kpis['emails_today']}\n- AI success rate: {kpis['ai_success_rate']}%\n- Operations: {kpis['operations_today']}\n- Pending escalations: {kpis['pending_escalations']}")
            return (f"Voici l'état actuel de la plateforme SNOC :\n\n**Comptes POS :** {stats['total']} total ({stats['unlocked']} actifs, {stats['locked']} verrouillés)\n**KPIs du jour :**\n- Emails traités : {kpis['emails_today']}\n- Taux de succès IA : {kpis['ai_success_rate']}%\n- Opérations : {kpis['operations_today']}\n- Escalades en attente : {kpis['pending_escalations']}")
    except Exception:
        pass

    if has_ops:
        try:
            ops = get_recent_operations(db, 5)
            if not ops:
                if is_ar:
                    return "لا توجد عمليات حديثة على منصة SNOC."
                if is_en:
                    return "No recent operations on SNOC platform."
                return "Aucune opération récente sur la plateforme SNOC."
            if is_ar:
                lines = ["إليك آخر العمليات على SNOC:"]
            elif is_en:
                lines = ["Here are the latest SNOC operations:"]
            else:
                lines = ["Voici les dernières opérations SNOC :"]
            for op in ops:
                lines.append(f"- {op.operation_type} \u2192 {op.status} ({op.created_at.strftime('%H:%M') if op.created_at else '?'})")
            return "\n".join(lines)
        except Exception:
            pass

    if has_esc:
        try:
            es = get_escalations(db)
            if not es:
                if is_ar:
                    return "لا توجد طلبات تصعيد معلقة على منصة SNOC."
                return "Aucune escalade en attente sur la plateforme SNOC."
            if is_ar:
                return f"يوجد **{len(es)} طلب تصعيد** معلق sur SNOC."
            return f"Il y a **{len(es)} escalade(s)** en attente de traitement sur SNOC."
        except Exception:
            pass

    if has_greet:
        if is_ar:
            return "مرحباً! أنا لابرينتي، مساعدك الذكي. يمكنك سؤالي عن أي شيء، أو عن منصة SNOC إذا كنت تريد معلومات عن حسابات نقاط البيع، المؤشرات، العمليات، أو التصعيدات."
        if is_en:
            return "Hello! I'm Laprenti, your intelligent assistant. Ask me anything, or ask about SNOC platform for POS accounts, KPIs, operations, or escalations."
        return "Bonjour ! Je suis Laprenti, votre assistant intelligent. Vous pouvez me poser des questions sur n'importe quel sujet, ou me demander des informations sur la plateforme SNOC (comptes POS, KPIs, opérations, escalades)."

    if has_thanks:
        if is_ar:
            return "العفو! أنا هنا لمساعدتك في أي وقت."
        if is_en:
            return "You're welcome! Happy to help."
        return "De rien ! Je suis là pour vous aider, sur SNOC ou autre chose."

    db.close()

    if is_ar:
        return "أنا لابرينتي، مساعدك الذكي. أسألني عن أي شيء!"
    if is_en:
        return "I'm Laprenti, your assistant. Ask me anything!"
    return "Je suis Laprenti, votre assistant. Demandez-moi n'importe quoi !"


def _history_to_messages(history: list[dict]) -> list[dict]:
    # Converts persisted Gemini-style history (role + parts) into OpenAI-style messages
    # with the system prompt prepended; "model" entries become "assistant" messages.
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for entry in history:
        role = "assistant" if entry.get("role") == "model" else entry.get("role", "user")
        parts = entry.get("parts", [])
        text_parts = [p.get("text", "") for p in parts if "text" in p]
        content = "\n".join(text_parts) if text_parts else ""
        if content:
            messages.append({"role": role, "content": content})
    return messages


def _call_local_llm(messages: list[dict]) -> str:
    # OpenAI-compatible client pointed at the local (Majesteye) LLM endpoint, with a short timeout.
    client = OpenAI(base_url=LOCAL_LLM_URL, api_key=LOCAL_LLM_API_KEY, timeout=httpx.Timeout(3, connect=2))
    resp = client.chat.completions.create(
        model=LOCAL_LLM_MODEL,
        messages=messages,
        temperature=0.7,
        max_tokens=4096,
    )
    return resp.choices[0].message.content or ""


def _call_gemini(messages: list[dict]) -> str:
    # Fallback provider: Google Gemini, reusing the OpenAI-style message list.
    client = genai.Client(api_key=GEMINI_API_KEY, http_options={"timeout": 5000})
    contents = []
    for msg in messages:
        # Gemini expects "model" as the assistant role name.
        role = "model" if msg["role"] == "assistant" else msg["role"]
        contents.append(genai_types.Content(
            role=role,
            parts=[genai_types.Part(text=msg["content"])],
        ))
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=contents,
        config=genai_types.GenerateContentConfig(
            temperature=0.7,
            max_output_tokens=4096,
        ),
    )
    if response.candidates and response.candidates[0].content.parts:
        return "".join(p.text for p in response.candidates[0].content.parts if p.text)
    return ""


def _llm_available() -> bool:
    # For local/private hosts, probe the TCP port to check whether the local LLM is up
    # before calling it; remote hosts are assumed reachable without a probe.
    host = LOCAL_LLM_URL.replace("http://", "").replace("https://", "").split("/")[0].split(":")[0]
    if host in ("localhost", "127.0.0.1", "") or host.startswith("192.168."):
        try:
            import socket
            port = int(LOCAL_LLM_URL.split(":")[-1].split("/")[0]) if ":" in LOCAL_LLM_URL else 8003
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            result = sock.connect_ex((host, port))
            sock.close()
            return result == 0
        except Exception:
            return False
    return True


def call_llm(state: ChatState) -> dict:
    # Increment the turn counter and rebuild the message list from persisted history.
    turn_count = state.get("turn_count", 0) + 1
    history = state.get("history", [])
    messages = _history_to_messages(history)

    # Preference chain: local LLM first, then Gemini, then the rule-based fallback.
    text = ""
    if _llm_available():
        try:
            text = _call_local_llm(messages)
        except Exception:
            pass

    if not text:
        try:
            text = _call_gemini(messages)
        except Exception:
            pass

    if not text:
        text = _fallback_response(_find_last_user_message(history) or "")

    # Append the answer as a model message and mark the turn done;
    # this implementation always answers in one step (no pending function calls).
    return {
        "history": [{"role": "model", "parts": [{"text": text}]}],
        "response_text": text,
        "pending_function_calls": [],
        "done": True,
        "turn_count": turn_count,
        "error": None,
    }


def _find_last_user_message(history: list[dict]) -> str | None:
    # Searches the history backwards for the most recent user text part.
    for entry in reversed(history):
        if entry.get("role") == "user":
            for p in entry.get("parts", []):
                if "text" in p:
                    return p["text"]
    return None


def execute_tools_node(state: ChatState) -> dict:
    # Executes every pending Gemini function call and appends the results
    # as function_response parts so the LLM can consume them on the next turn.
    pending_calls = state.get("pending_function_calls", [])
    if not pending_calls:
        return {"pending_function_calls": []}

    db = SessionLocal()
    try:
        history_updates = []
        for fc in pending_calls:
            result = execute_tool(fc["name"], fc.get("args", {}), db)
            # Make the result JSON-safe (UUIDs, datetimes) before storing it in the history.
            safe_result = json.loads(json.dumps(result, default=str))
            history_updates.append({
                "role": "user",
                "parts": [{"function_response": {"name": fc["name"], "response": {"result": safe_result}}}],
            })
        return {"history": history_updates, "pending_function_calls": [], "error": None}
    except Exception as e:
        return {"error": str(e), "pending_function_calls": []}
    finally:
        db.close()


def should_continue(state: ChatState) -> str:
    # Router: only go to tools when the LLM requested function calls; any other
    # condition (done, error, turn limit) ends the conversation.
    if state.get("done"):
        return "end"
    if state.get("error"):
        return "end"
    if state.get("pending_function_calls"):
        return "tools"
    if state.get("turn_count", 0) >= MAX_TURNS:
        return "end"
    return "end"
