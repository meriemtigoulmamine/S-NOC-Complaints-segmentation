"""
SNOC LangGraph Workflow — Graph definition.

Builds the LangGraph ``StateGraph`` that orchestrates the email processing
pipeline.

::

    START
      ↓
    load_incoming_email
      ↓
    verify_whitelist
      ↓
    persist_whitelist_status
      ├── not_authorized → escalate_request → send_notification_email → send_reply_email → persist_final_status → END
      └── authorized → check_reply
                          ├── new_request → extract_request_data
                          └── reply → resolve_parent_email → load_parent_request
                                          → check_reply_limit
                                              ├── exceeded → escalate_request → send_notification_email → send_reply_email → persist_final_status → END
                                              └── ok → extract_request_data
                                                         ↓
                                               extract_request_data ─── LLM
                                                  ├── failure → escalate_request → send_notification_email → send_reply_email → persist_final_status → END
                                                  └── success → validate_request
                                                                 ↓
                                                         persist_validation_results
                                                            ├── escalate (DB error) → escalate_request → send_notification_email → send_reply_email → persist_final_status → END
                                                            ├── feedback (validation failed) → send_feedback_email
                                                           │                                → persist_final_status → END
                                                           └── passed → route by request_type:
                                                                  ├── VPN             → vpn_handler
                                                                  ├── OTP Update       → otp_handler
                                                                  ├── Password Reset  → password_reset_handler
                                                                  └── Unlock Account  → account_unlock_handler
                                                                                          ↓
                                                                                  send_reply_email
                                                                                          ↓
                                                                                  persist_final_status → END
"""

from __future__ import annotations

import logging

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from workflow.nodes.account_unlock_handler import account_unlock_handler
from workflow.nodes.check_reply import (
    check_reply,
    route_after_check_reply,
)
from workflow.nodes.check_reply_limit import (
    check_reply_limit,
    route_after_reply_limit,
)
from workflow.nodes.escalate_request import escalate_request
from workflow.nodes.send_notification_email import send_notification_email
from workflow.nodes.extract_request_data import (
    extract_request_data,
    route_after_extract,
)
from workflow.nodes.load_incoming_email import load_incoming_email
from workflow.nodes.load_parent_request import load_parent_request
from workflow.nodes.otp_handler import otp_handler
from workflow.nodes.password_reset_handler import password_reset_handler
from workflow.nodes.persist_final_status import persist_final_status
from workflow.nodes.persist_validation_results import (
    persist_validation_results,
    route_after_persist_validation,
)
from workflow.nodes.persist_whitelist_status import (
    persist_whitelist_status,
    route_after_persist_whitelist,
)
from workflow.nodes.resolve_parent_email import resolve_parent_email
from workflow.nodes.send_feedback_email import send_feedback_email
from workflow.nodes.send_reply_email import send_reply_email
from workflow.nodes.validate_request import validate_request
from workflow.nodes.vpn_handler import vpn_handler
from workflow.nodes.verify_whitelist import verify_whitelist
from workflow.state import WorkflowState

logger = logging.getLogger(__name__)

# ── Node label constants ───────────────────────────────────────────────

_NODE_LOAD = "load_incoming_email"
_NODE_VERIFY = "verify_whitelist"
_NODE_PERSIST_WL = "persist_whitelist_status"
_NODE_CHECK_REPLY = "check_reply"
_NODE_RESOLVE_PARENT = "resolve_parent_email"
_NODE_LOAD_PARENT = "load_parent_request"
_NODE_CHECK_REPLY_LIMIT = "check_reply_limit"
_NODE_EXTRACT = "extract_request_data"
_NODE_VALIDATE = "validate_request"
_NODE_PERSIST_VALIDATION = "persist_validation_results"
_NODE_SEND_FEEDBACK = "send_feedback_email"
_NODE_SEND_REPLY = "send_reply_email"
_NODE_VPN = "vpn_handler"
_NODE_OTP = "otp_handler"
_NODE_PASSWORD_RESET = "password_reset_handler"
_NODE_ACCOUNT_UNLOCK = "account_unlock_handler"
_NODE_ESCALATE = "escalate_request"
_NODE_NOTIFY_SUPERVISORS = "send_notification_email"
_NODE_FINAL = "persist_final_status"


def build_graph() -> StateGraph:
    """Construct and return the compiled LangGraph workflow.

    All 19 nodes are wired with conditional edges for routing decisions
    at each split point.

    Returns:
        A compiled :class:`langgraph.graph.StateGraph` ready for invocation.
    """
    builder = StateGraph(WorkflowState)

    # ── Add nodes ────────────────────────────────────────────────────────
    builder.add_node(_NODE_LOAD, load_incoming_email)
    builder.add_node(_NODE_VERIFY, verify_whitelist)
    builder.add_node(_NODE_PERSIST_WL, persist_whitelist_status)
    builder.add_node(_NODE_CHECK_REPLY, check_reply)
    builder.add_node(_NODE_RESOLVE_PARENT, resolve_parent_email)
    builder.add_node(_NODE_LOAD_PARENT, load_parent_request)
    builder.add_node(_NODE_CHECK_REPLY_LIMIT, check_reply_limit)
    builder.add_node(_NODE_EXTRACT, extract_request_data)
    builder.add_node(_NODE_VALIDATE, validate_request)
    builder.add_node(_NODE_PERSIST_VALIDATION, persist_validation_results)
    builder.add_node(_NODE_SEND_FEEDBACK, send_feedback_email)
    builder.add_node(_NODE_SEND_REPLY, send_reply_email)
    builder.add_node(_NODE_VPN, vpn_handler)
    builder.add_node(_NODE_OTP, otp_handler)
    builder.add_node(_NODE_PASSWORD_RESET, password_reset_handler)
    builder.add_node(_NODE_ACCOUNT_UNLOCK, account_unlock_handler)
    builder.add_node(_NODE_ESCALATE, escalate_request)
    builder.add_node(_NODE_NOTIFY_SUPERVISORS, send_notification_email)
    builder.add_node(_NODE_FINAL, persist_final_status)

    # ── Edges ────────────────────────────────────────────────────────────
    # START → load → verify → persist whitelist
    builder.add_edge(START, _NODE_LOAD)
    builder.add_edge(_NODE_LOAD, _NODE_VERIFY)
    builder.add_edge(_NODE_VERIFY, _NODE_PERSIST_WL)

    # ── After persist whitelist: route by authorization ─────────────────
    builder.add_conditional_edges(
        _NODE_PERSIST_WL,
        route_after_persist_whitelist,
        {
            "authorized": _NODE_CHECK_REPLY,
            "not_authorized": _NODE_ESCALATE,
        },
    )

    # ── After check reply: route by new vs reply ────────────────────────
    builder.add_conditional_edges(
        _NODE_CHECK_REPLY,
        route_after_check_reply,
        {
            "new_request": _NODE_EXTRACT,
            "reply": _NODE_RESOLVE_PARENT,
        },
    )

    # ── Reply path: resolve parent → load parent → check reply limit ────
    builder.add_edge(_NODE_RESOLVE_PARENT, _NODE_LOAD_PARENT)
    builder.add_edge(_NODE_LOAD_PARENT, _NODE_CHECK_REPLY_LIMIT)

    # ── After check reply limit: ok → extract; exceeded → escalate ─────
    builder.add_conditional_edges(
        _NODE_CHECK_REPLY_LIMIT,
        route_after_reply_limit,
        {
            "ok": _NODE_EXTRACT,
            "exceeded": _NODE_ESCALATE,
        },
    )

    # ── After extract: success → validate; failure → escalate ──────────
    builder.add_conditional_edges(
        _NODE_EXTRACT,
        route_after_extract,
        {
            "success": _NODE_VALIDATE,
            "failure": _NODE_ESCALATE,
        },
    )

    # ── Validate always goes to persist_validation_results ──────────────
    builder.add_edge(_NODE_VALIDATE, _NODE_PERSIST_VALIDATION)

    # ── After persist validation: route by outcome ──────────────────────
    builder.add_conditional_edges(
        _NODE_PERSIST_VALIDATION,
        route_after_persist_validation,
        {
            "vpn": _NODE_VPN,
            "otp": _NODE_OTP,
            "password_reset": _NODE_PASSWORD_RESET,
            "account_unlock": _NODE_ACCOUNT_UNLOCK,
            "feedback": _NODE_SEND_FEEDBACK,
            "escalate": _NODE_ESCALATE,
        },
    )

    # ── Handlers go to send_reply_email; escalation goes through
    #     send_notification_email first, then send_reply_email.
    #     (send_feedback_email already sends its own email, so it goes
    #      directly to final)
    builder.add_edge(_NODE_VPN, _NODE_SEND_REPLY)
    builder.add_edge(_NODE_OTP, _NODE_SEND_REPLY)
    builder.add_edge(_NODE_PASSWORD_RESET, _NODE_SEND_REPLY)
    builder.add_edge(_NODE_ACCOUNT_UNLOCK, _NODE_SEND_REPLY)
    builder.add_edge(_NODE_ESCALATE, _NODE_NOTIFY_SUPERVISORS)
    builder.add_edge(_NODE_NOTIFY_SUPERVISORS, _NODE_SEND_REPLY)
    builder.add_edge(_NODE_SEND_REPLY, _NODE_FINAL)
    builder.add_edge(_NODE_SEND_FEEDBACK, _NODE_FINAL)
    builder.add_edge(_NODE_FINAL, END)

    # ── Compile with checkpointing ───────────────────────────────────────
    checkpointer = InMemorySaver()
    graph = builder.compile(checkpointer=checkpointer)

    logger.info("LangGraph compiled with %d node(s)", len(graph.nodes))

    return graph


if __name__ == "__main__":
    # Standalone utility: render the graph topology as a Mermaid PNG
    # (workflow_graph.png) for documentation purposes.

    _g = build_graph()
    _png = _g.get_graph().draw_mermaid_png()
    with open("workflow_graph.png", "wb") as _f:
        _f.write(_png)
    print("Saved workflow_graph.png")
