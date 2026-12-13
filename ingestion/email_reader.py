"""
SNOC Ingestion — Email Reader.

Handles IMAP connection to Gmail, polling for unseen messages, and
parsing each email into a structured dictionary ready for database
insertion.
"""

import email
import imaplib
import json
import logging
import re
import uuid
from datetime import datetime, timezone
from email.header import decode_header, make_header
from email.message import Message
from typing import List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Patterns used by _clean_body() to normalise line breaks and repeated spaces.
_WHITESPACE_PATTERN = re.compile(r"[\r\n]+")
_MULTI_SPACE = re.compile(r" {2,}")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _decode_str(header_value: str | bytes | None) -> str:
    """Decode an email header (e.g. Subject, From) handling encoded words."""
    if header_value is None:
        return ""
    # If it is already a string, try to decode via decode_header anyway
    # in case it contains =?utf-8?B?...?= encoded words.
    decoded_parts: List[bytes | str] = []
    for part, charset in decode_header(header_value):
        if isinstance(part, bytes):
            try:
                decoded_parts.append(part.decode(charset or "utf-8", errors="replace"))
            except (LookupError, TypeError):
                decoded_parts.append(part.decode("utf-8", errors="replace"))
        else:
            decoded_parts.append(part)
    return "".join(decoded_parts)


def _extract_email_address(from_header: str) -> str:
    """Extract the email address from a ``"Name <addr>"`` header value."""
    # Try to parse as proper RFC822 address
    from_addr = email.utils.parseaddr(from_header)
    if from_addr[1]:  # (realname, email)
        return from_addr[1]
    # Fallback: just strip whitespace
    return from_header.strip()


def _parse_date(date_header: str | None) -> datetime:
    """Parse an RFC2822 date header, falling back to current UTC time."""
    if date_header:
        try:
            parsed = email.utils.parsedate_to_datetime(date_header)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed
        except Exception:
            logger.warning("Could not parse date header: %s", date_header)
    return datetime.now(timezone.utc)


def _find_plain_text(msg: Message) -> str:
    """Walk the MIME tree and return the first text/plain payload, or
    fallback to text/html, or return an empty string."""

    def _walk(m: Message) -> str | None:
        if m.is_multipart():
            for part in m.walk():
                # walk() already recurses into parts, but we must
                # skip the multipart wrapper itself.
                if part.get_content_maintype() == "multipart":
                    continue
                ct = part.get_content_type()
                payload = _get_decoded_payload(part)
                if ct == "text/plain" and payload:
                    return payload
            # Fallback: look for HTML
            for part in m.walk():
                if part.get_content_maintype() == "multipart":
                    continue
                ct = part.get_content_type()
                payload = _get_decoded_payload(part)
                if ct == "text/html" and payload:
                    return _strip_html(payload)
            return ""
        else:
            return _get_decoded_payload(m) or ""

    result = _walk(msg)
    return result or ""


def _get_decoded_payload(part: Message) -> str | None:
    """Return the decoded payload of a MIME part as a string, or None."""
    raw = part.get_payload(decode=True)
    if raw is None:
        return None
    charset = part.get_content_charset() or "utf-8"
    try:
        return raw.decode(charset, errors="replace")
    except (LookupError, TypeError):
        return raw.decode("utf-8", errors="replace")


def _strip_html(html: str) -> str:
    """Remove HTML tags and decode common entities for plain-text fallback."""
    text = re.sub(r"<[^>]+>", " ", html)
    text = text.replace("&nbsp;", " ")
    text = text.replace("&amp;", "&")
    text = text.replace("&lt;", "<")
    text = text.replace("&gt;", ">")
    text = text.replace("&quot;", '"')
    return text


def _clean_body(body: str) -> str:
    """Normalise excessive whitespace in the extracted body."""
    # Replace runs of newlines/carriage-returns with a single newline
    body = _WHITESPACE_PATTERN.sub("\n", body)
    # Collapse multiple spaces (but preserve single newlines)
    body = _MULTI_SPACE.sub(" ", body)
    return body.strip()


# ---------------------------------------------------------------------------
# EmailReader
# ---------------------------------------------------------------------------

class EmailReader:
    """Connect to Gmail via IMAP, poll for unseen emails, and return
    parsed dictionaries ready for database insertion.
    """

    def __init__(self, email_address: str, app_password: str) -> None:
        self.email_address = email_address
        self.app_password = app_password
        self.mail: Optional[imaplib.IMAP4_SSL] = None

    # ------------------------------------------------------------------
    # Connection management
    # ------------------------------------------------------------------

    def connect(self) -> None:
        """Open an SSL connection to Gmail's IMAP server and log in."""
        logger.info("Connecting to %s as %s ...", "imap.gmail.com", self.email_address)
        self.mail = imaplib.IMAP4_SSL("imap.gmail.com")
        self.mail.login(self.email_address, self.app_password)
        self.mail.select("INBOX")
        logger.info("IMAP connection established.")

    def disconnect(self) -> None:
        """Log out and close the IMAP connection."""
        if self.mail is not None:
            try:
                self.mail.logout()
            except Exception:
                logger.exception("Error during IMAP logout (ignored).")
            finally:
                self.mail = None
        logger.info("IMAP connection closed.")

    def reconnect(self) -> None:
        """Convenience: disconnect then connect again."""
        self.disconnect()
        self.connect()

    # ------------------------------------------------------------------
    # Polling
    # ------------------------------------------------------------------

    def poll_unseen(self) -> List[dict]:
        """Fetch all UNSEEN emails, parse them, and return a list of
        parsed dictionaries.

        Each dict contains::

            email_id         : str   (UUID v4)
            requester_email  : str
            subject          : str
            body             : str   (plain text, cleaned)
            raw_email        : str   (full RFC822 message, JSON-escaped)
            timestamp        : str   (ISO-8601 datetime in UTC)
        """
        if self.mail is None:
            raise ConnectionError("IMAP not connected. Call connect() first.")

        # 1. Search for unseen messages
        result, data = self.mail.search(None, "UNSEEN")
        if result != "OK":
            logger.warning("IMAP search returned status: %s", result)
            return []

        # IMAP returns the matching sequence numbers as one space-separated bytes blob.
        message_ids = data[0].split()
        if not message_ids:
            logger.debug("No unseen messages found.")
            return []

        logger.info("Found %d unseen message(s).", len(message_ids))

        parsed_emails: List[dict] = []
        for mid in message_ids:
            try:
                parsed = self._fetch_and_parse(mid)
                if parsed:
                    parsed_emails.append(parsed)
            except Exception:
                logger.exception("Failed to fetch/parse message %s — skipping.", mid)

        return parsed_emails

    # ------------------------------------------------------------------
    # Single message fetch + parse
    # ------------------------------------------------------------------

    def _fetch_and_parse(self, message_id: bytes) -> dict | None:
        """Fetch a single RFC822 message and return the parsed dict.

        Parameters
        ----------
        message_id : bytes
            The IMAP message sequence number (as returned by search).

        Returns
        -------
        dict | None
            Parsed email data, or None if the fetch failed.
        """
        if self.mail is None:
            return None

        result, msg_data = self.mail.fetch(message_id, "(RFC822)")
        if result != "OK":
            logger.warning("Failed to fetch message %s.", message_id)
            return None

        # msg_data is a list of tuples: (b'... (RFC822 ...)', b'raw bytes')
        raw_email_bytes: bytes | None = None
        for part in msg_data:
            if isinstance(part, tuple):
                raw_email_bytes = part[1]
                break

        if raw_email_bytes is None:
            logger.warning("No RFC822 data for message %s.", message_id)
            return None

        # Parse the RFC822 bytes
        msg: Message = email.message_from_bytes(raw_email_bytes)

        # --- Subject ---
        raw_subject = msg.get("Subject", "")
        subject = _decode_str(raw_subject)

        # --- From (email address) ---
        raw_from = msg.get("From", "")
        requester_email = _extract_email_address(_decode_str(raw_from))

        # --- Body ---
        body = _find_plain_text(msg)
        body = _clean_body(body)

        # --- Date ---
        received_at_dt = _parse_date(msg.get("Date"))
        timestamp = received_at_dt.isoformat(timespec="seconds")

        # --- Reply-to (parent Message-ID if this is a reply) ---
        raw_reply_to = msg.get("In-Reply-To", "")
        reply_to = raw_reply_to.strip("<> ") if raw_reply_to else None

        # --- Message-ID (used as email_id for threading) ---
        # Use the sender's Message-ID as the DB primary key (deduplication key);
        # fall back to a random UUID when the header is missing.
        raw_msg_id = msg.get("Message-ID", "")
        email_id = raw_msg_id.strip("<> ") if raw_msg_id else str(uuid.uuid4())

        # --- Raw email as JSON-escaped string (for JSONB column) ---
        # Decode the raw message; the latin-1 fallback guarantees any byte
        # sequence can be decoded (no UnicodeDecodeError).
        try:
            raw_email_str = raw_email_bytes.decode("utf-8", errors="replace")
        except Exception:
            raw_email_str = raw_email_bytes.decode("latin-1", errors="replace")
        raw_email_json = json.dumps(raw_email_str)

        parsed = {
            "email_id": email_id,
            "requester_email": requester_email,
            "subject": subject,
            "body": body,
            "raw_email": raw_email_json,
            "timestamp": timestamp,
            "reply_to": reply_to,
        }

        # Mark as SEEN *after* successful parse so we don't lose messages
        # that failed to parse (they will be retried on next poll).
        try:
            self.mail.store(message_id, "+FLAGS", "\\SEEN")
        except Exception:
            logger.exception("Failed to mark message %s as SEEN.", message_id)

        logger.info(
            "Parsed email id=%s from=%s subject=%r",
            email_id,
            requester_email,
            subject[:60],
        )
        return parsed
