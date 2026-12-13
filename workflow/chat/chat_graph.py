"""
Chat assistant graph: a ReAct-style loop (call_llm -> execute_tools -> call_llm)
backed by a LangGraph StateGraph, terminated via the `done` flag.
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from workflow.chat.chat_nodes import call_llm, execute_tools_node, should_continue
from workflow.chat.chat_state import ChatState

# Node names for the two phases of the ReAct loop.
_NODE_LLM = "call_llm"
_NODE_TOOLS = "execute_tools"


def build_chat_graph():
    # The graph alternates between the LLM node and the tool-execution node.
    builder = StateGraph(ChatState)

    builder.add_node(_NODE_LLM, call_llm)
    builder.add_node(_NODE_TOOLS, execute_tools_node)

    # Every conversation starts with an LLM call.
    builder.add_edge(START, _NODE_LLM)

    # After each LLM call, route to tool execution if the model requested tools, otherwise end.
    builder.add_conditional_edges(
        _NODE_LLM,
        should_continue,
        {"tools": _NODE_TOOLS, "end": END},
    )

    # Tool results are fed back into the LLM for the next turn.
    builder.add_edge(_NODE_TOOLS, _NODE_LLM)

    graph = builder.compile()
    return graph


_chat_graph = None


def get_chat_graph():
    global _chat_graph
    # Lazy singleton: the graph is compiled once and reused by all requests.
    if _chat_graph is None:
        _chat_graph = build_chat_graph()
    return _chat_graph
