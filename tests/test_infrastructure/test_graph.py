"""
Tests for ``workflow.graph`` — the LangGraph graph builder.

Covers:
* :func:`build_graph` compiles without errors
* Graph structure (nodes, edges) once the team wires them in
"""

from __future__ import annotations

import pytest
from langgraph.graph import StateGraph

from workflow.graph import build_graph
from workflow.state import WorkflowState


class TestBuildGraph:
    """Tests for the graph builder."""

    def test_returns_compiled_graph(self):
        """build_graph returns a compiled graph ready for invocation."""
        graph = build_graph()
        assert graph is not None
        assert hasattr(graph, "invoke")

    def test_graph_has_checkpointer(self):
        """The compiled graph includes a checkpointer for persistence."""
        graph = build_graph()
        assert graph.checkpointer is not None

    def test_graph_state_type_is_workflow_state(self):
        """The graph builder uses WorkflowState as its schema."""
        # Build a fresh graph and inspect its channels
        graph = build_graph()
        # The compiled graph should have channels matching WorkflowState fields
        assert hasattr(graph, "channels")
        for field in WorkflowState.__annotations__:
            assert field in graph.channels, (
                f"Channel '{field}' missing from graph"
            )

    def test_graph_invoke_with_thread_id_returns_state(self):
        """Invoking the graph with a valid state and thread_id returns a state dict.

        The checkpointer requires ``configurable.thread_id`` — this is
        the minimum config needed for ``graph.invoke``.
        """
        graph = build_graph()

        initial_state = WorkflowState(
            email_id="test_001",
            requester_email="user@djezzy.dz",
            subject="Test",
            body="Body",
            raw_email="{}",
            timestamp="2026-07-13T10:00:00Z",
            status="received",
            replies_count=0,
            whitelisted=False,
            request_type=None,
            pos_code=None,
            pos_name=None,
            otp_number=None,
            error_message=None,
            reply_to=None,
            region=None,
            feedback=None,
        )

        result = graph.invoke(
            initial_state,
            config={"configurable": {"thread_id": "test_thread_001"}},
        )
        assert isinstance(result, dict)
        assert result["email_id"] == "test_001"

    def test_graph_has_start_node(self):
        """The graph has the built-in START node."""
        graph = build_graph()
        assert "__start__" in graph.nodes

    def test_current_graph_has_expected_nodes(self):
        """The graph contains all 17 wired nodes."""
        graph = build_graph()
        custom_nodes = {
            "load_incoming_email",
            "verify_whitelist",
            "persist_whitelist_status",
            "check_reply",
            "resolve_parent_email",
            "load_parent_request",
            "check_reply_limit",
            "extract_request_data",
            "validate_request",
            "persist_validation_results",
            "send_feedback_email",
            "send_reply_email",
            "vpn_handler",
            "otp_handler",
            "password_reset_handler",
            "account_unlock_handler",
            "escalate_request",
            "persist_final_status",
        }
        node_set = set(graph.nodes.keys())
        assert "__start__" in node_set
        assert custom_nodes.issubset(node_set), (
            f"Missing nodes: {custom_nodes - node_set}"
        )
        # 19 nodes = START + END + 17 custom workflow nodes.
        assert len(graph.nodes) == 19
