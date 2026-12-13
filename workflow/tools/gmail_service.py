"""
SNOC Workflow — Gmail Service.

Provides ``send_email()`` which sends feedback emails to requesters via
SMTP (STARTTLS).  Configuration is read from environment variables
(see ``workflow.config.settings``).

Architecture reference:
    "Gmail Service — Sends feedback emails to requesters after validation
    failures or whenever user input is required."
"""

from __future__ import annotations

import smtplib
import time
from email.mime.text import MIMEText
from email.utils import formatdate, make_msgid
from typing import Any, Optional

from workflow.config.settings import (
    MAIL_FROM,
    SMTP_HOST,
    SMTP_PASSWORD,
    SMTP_PORT,
    SMTP_USERNAME,
)
from workflow.logging.logger import get_logger

logger = get_logger(__name__)


def send_email(
    to: Optional[str],
    subject: Optional[str],
    body: Optional[str],
    in_reply_to: Optional[str] = None,
    references: Optional[str] = None,
) -> dict[str, Any]:
    """Send a plain-text email via SMTP.

    Args:
        to:         Recipient email address.
        subject:    Email subject line.
        body:       Plain-text email body.
        in_reply_to: Message-ID this email replies to (optional).
        references:  Message-ID chain for threading (optional).

    Returns:
        A dict with ``success`` (bool) and ``message`` (str) keys.
    """
    start = time.time()

    # ── Early validation ────────────────────────────────────────────────
    if not to:
        logger.error("send_email called with empty/missing recipient")
        return {"success": False, "message": "Recipient address is empty"}

    # This tool intentionally supports exactly one recipient per send.
    if "," in to:
        logger.error("send_email does not support multiple recipients: %s", to)
        return {
            "success": False,
            "message": "Multiple recipients are not supported",
        }

    # ── Build the message ───────────────────────────────────────────────
    # Normalize None subject/body to "" so MIMEText always receives a string.
    body_text = body if body is not None else ""
    subject_text = subject if subject is not None else ""

    msg = MIMEText(body_text, _subtype="plain", _charset="utf-8")
    msg["From"] = MAIL_FROM
    msg["To"] = to
    msg["Subject"] = subject_text
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid()
    # Threading headers are only added when a reply context is provided (RFC 5322 angle brackets).
    if in_reply_to:
        msg["In-Reply-To"] = f"<{in_reply_to}>"
        if references:
            msg["References"] = f"<{references}>"

    msg_str = msg.as_string()

    # ── Send via SMTP ───────────────────────────────────────────────────
    # Never raises: every SMTP/network/unexpected error below is converted into a failure dict.
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            # Empty-string fallback keeps login() callable when credentials are unset;
            # a resulting auth failure is caught below.
            server.login(SMTP_USERNAME or "", SMTP_PASSWORD or "")
            server.sendmail(MAIL_FROM, [to], msg_str)

        elapsed = int((time.time() - start) * 1000)
        logger.info(
            "Email sent to %s (subject=%r) in %dms",
            to,
            subject_text,
            elapsed,
        )
        return {"success": True, "message": f"Email sent to {to}"}

    except smtplib.SMTPAuthenticationError as exc:
        logger.error("SMTP authentication failed for %s: %s", to, exc)
        return {
            "success": False,
            "message": f"SMTP authentication failed: {exc}",
        }
    except smtplib.SMTPException as exc:
        logger.error("SMTP error sending to %s: %s", to, exc)
        return {"success": False, "message": str(exc)}
    except OSError as exc:
        logger.error("Connection error sending to %s: %s", to, exc)
        return {"success": False, "message": str(exc)}
    except Exception as exc:
        logger.error("Unexpected error sending to %s: %s", to, exc)
        return {"success": False, "message": f"Unexpected error: {exc}"}
