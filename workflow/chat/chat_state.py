"""
ChatState: LangGraph state of the chat assistant.

`history` uses a custom reducer (operator.add) so nodes returning message lists
append to the existing history instead of overwriting it.
"""

from __future__ import annotations

from typing import Annotated, Optional

from typing_extensions import TypedDict
import operator


class ChatState(TypedDict):
    conversation_id: str
    # Messages in Gemini-style parts format; accumulates across turns via operator.add.
    history: Annotated[list[dict], operator.add]
    response_text: str
    # Function calls requested by the LLM that still need to be executed.
    pending_function_calls: list[dict]
    turn_count: int
    done: bool
    error: Optional[str]
