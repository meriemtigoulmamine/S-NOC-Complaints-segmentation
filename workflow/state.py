"""
SNOC LangGraph Workflow — State definition.

Defines the LangGraph state as a ``TypedDict``, representing the working
memory for email processing.  Every field is documented with its purpose
as defined in the architecture document.

The database is the source of truth; the state is temporary working memory
that is synchronised back to the database at key transition points.
"""

from __future__ import annotations

from typing import Optional

from typing_extensions import TypedDict


class WorkflowState(TypedDict):
    """State definition for the SNOC email complaint workflow.

    This ``TypedDict`` represents the working memory of the LangGraph pipeline.
    Fields are populated at different stages of the workflow:

    * **Initial** — loaded from the database when a new email is picked up.
    * **Enriched** — by the whitelist check, extraction, and validation nodes.
    * **Final** — status and feedback reflect the outcome of processing.

    Each field corresponds to a column in the ``emails`` database table.
    """

    # ── Identity & Traceability ─────────────────────────────────────────

    email_id: str
    """Unique email identifier."""

    workflow_id: str
    """Unique workflow run identifier (for logging and tracing). Default: ''."""

    # ── Raw Email Fields (loaded from DB before graph starts) ────────────

    requester_email: str
    """Sender email address. Loaded directly from the database."""

    subject: str
    """Email subject line. Loaded from database."""

    body: str
    """Plain text email body. Loaded from database."""

    raw_email: str
    """Original MIME message stored for traceability. Loaded from database."""

    timestamp: str
    """Reception timestamp in ISO format. Loaded from database."""

    # ── Extraction Results (filled by Extraction node) ───────────────────

    request_type: Optional[str]
    """Type of request. Examples: Unlock Account, Password Reset, OTP Update, POS Registration. Initially None."""

    pos_code: Optional[str]
    """POS identifier extracted from the email body. Initially None."""

    pos_name: Optional[str]
    """Human-readable POS name. Initially None."""

    otp_number: Optional[str]
    """OTP supplied by the requester. Initially None."""

    error_message: Optional[str]
    """Any application error message included by the requester. Initially None."""

    # ── Workflow Control ─────────────────────────────────────────────────

    status: str
    """Workflow status. Possible values: received, processing, awaiting_reply, completed, escalated, failed. Default: 'received'."""

    replies_count: int
    """Number of replies received for this request. Default: 0."""

    # ── Reply Handling (filled by Check Reply node) ──────────────────────

    reply_to: Optional[str]
    """Reference to the original email ID. Only populated when processing replies. Initially None."""

    # ── Whitelist & AD (filled by Check Whitelist node) ──────────────────

    whitelisted: bool
    """Whether the sender is authorised. True if sender exists inside Active Directory. Default: False."""

    region: Optional[str]
    """Region obtained from Active Directory lookup. Initially None."""

    # ── Validation (filled by Validation node) ───────────────────────────

    validation_passed: bool
    """Whether the last validation run passed. Default: False."""

    feedback: Optional[str]
    """Validation feedback sent to the requester. Example: 'POS code is missing.' Initially None."""


