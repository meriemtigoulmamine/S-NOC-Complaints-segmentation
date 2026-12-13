"""Workflow nodes package.

Each module in this package implements exactly one LangGraph node of the
email-complaint workflow (load email, verify whitelist, check reply, ...),
plus any conditional-edge router functions that decide the next node.
"""
