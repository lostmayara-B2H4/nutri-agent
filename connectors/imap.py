"""Generic IMAP connector (SSL) — works with Gmail, Outlook.com, Fastmail, etc."""
from __future__ import annotations

import email
import imaplib
import logging
import time
from datetime import datetime
from email.header import decode_header
from email.utils import parsedate_to_datetime
from typing import TYPE_CHECKING

from connectors.base import AbstractEmailConnector, EmailMessage

if TYPE_CHECKING:
    from config.settings import Settings

logger = logging.getLogger(__name__)

_MAX_RETRIES = 3
_RETRY_DELAY = 5  # seconds


def _decode_mime_words(s: str | bytes | None) -> str:
    if s is None:
        return ""
    if isinstance(s, bytes):
        s = s.decode("utf-8", errors="replace")
    parts = decode_header(s)
    decoded = []
    for part, charset in parts:
        if isinstance(part, bytes):
            decoded.append(part.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(part)
    return "".join(decoded)


def _extract_body(msg: email.message.Message) -> str:
    """Extract plain-text body from a (possibly multipart) email."""
    body_parts: list[str] = []
    if msg.is_multipart():
        for part in msg.walk():
            ct = part.get_content_type()
            cd = str(part.get("Content-Disposition", ""))
            if ct == "text/plain" and "attachment" not in cd:
                charset = part.get_content_charset() or "utf-8"
                payload = part.get_payload(decode=True)
                if payload:
                    body_parts.append(payload.decode(charset, errors="replace"))
    else:
        charset = msg.get_content_charset() or "utf-8"
        payload = msg.get_payload(decode=True)
        if payload:
            body_parts.append(payload.decode(charset, errors="replace"))
    return "\n".join(body_parts)


class ImapConnector(AbstractEmailConnector):
    """SSL IMAP connector with retry logic."""

    def __init__(self, settings: "Settings") -> None:
        self._host = settings.IMAP_HOST
        self._port = settings.IMAP_PORT
        self._username = settings.IMAP_USERNAME
        self._password = settings.IMAP_PASSWORD
        self._imap: imaplib.IMAP4_SSL | None = None

    # ── connection ────────────────────────────────────────────────────────────

    def connect(self) -> None:
        last_err: Exception | None = None
        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                logger.info(
                    "IMAP connect %s:%s (attempt %d)", self._host, self._port, attempt
                )
                self._imap = imaplib.IMAP4_SSL(self._host, self._port)
                self._imap.login(self._username, self._password)
                logger.info("IMAP login OK for %s", self._username)
                return
            except (imaplib.IMAP4.error, OSError) as exc:
                last_err = exc
                logger.warning("IMAP connect failed (attempt %d): %s", attempt, exc)
                if attempt < _MAX_RETRIES:
                    time.sleep(_RETRY_DELAY * attempt)
        raise ConnectionError(
            f"IMAP connect failed after {_MAX_RETRIES} attempts: {last_err}"
        )

    def disconnect(self) -> None:
        if self._imap is None:
            return
        try:
            self._imap.logout()
        except Exception:
            pass
        finally:
            self._imap = None

    def _ensure_connected(self) -> imaplib.IMAP4_SSL:
        if self._imap is None:
            self.connect()
        assert self._imap is not None
        return self._imap

    # ── folders ───────────────────────────────────────────────────────────────

    def list_folders(self) -> list[str]:
        imap = self._ensure_connected()
        _, raw = imap.list()
        folders: list[str] = []
        for item in (raw or []):
            if isinstance(item, bytes):
                decoded = item.decode("utf-8", errors="replace")
                # Format: (\HasNoChildren) "/" "INBOX"
                parts = decoded.split('"')
                if len(parts) >= 3:
                    folders.append(parts[-2])
        return folders

    # ── fetch ─────────────────────────────────────────────────────────────────

    def fetch_unread(
        self, folder: str = "INBOX", limit: int = 50
    ) -> list[EmailMessage]:
        imap = self._ensure_connected()

        # Select folder (readonly=False so we can mark as read)
        status, _ = imap.select(f'"{folder}"')
        if status != "OK":
            raise ConnectionError(f"Cannot SELECT folder: {folder}")

        _, msg_ids_raw = imap.search(None, "UNSEEN")
        if not msg_ids_raw or not msg_ids_raw[0]:
            return []

        msg_ids = msg_ids_raw[0].split()
        msg_ids = msg_ids[-limit:]  # most recent first

        messages: list[EmailMessage] = []
        for uid in msg_ids:
            try:
                _, raw_data = imap.fetch(uid, "(RFC822)")
                if not raw_data or raw_data[0] is None:
                    continue
                raw_email = raw_data[0][1]  # type: ignore[index]
                if not isinstance(raw_email, bytes):
                    continue
                msg = email.message_from_bytes(raw_email)

                subject = _decode_mime_words(msg.get("Subject", ""))
                sender = _decode_mime_words(msg.get("From", ""))
                date_str = msg.get("Date", "")
                try:
                    date = parsedate_to_datetime(date_str)
                except Exception:
                    date = datetime.utcnow()

                raw_body = _extract_body(msg)
                body = raw_body[:300]

                messages.append(
                    EmailMessage(
                        id=uid.decode(),
                        subject=subject,
                        body=body,
                        sender=sender,
                        date=date,
                        folder=folder,
                        raw_body=raw_body,
                    )
                )
            except Exception as exc:
                logger.warning("Error processing message uid=%s: %s", uid, exc)
                continue

        return messages

    # ── mark read ─────────────────────────────────────────────────────────────

    def mark_read(self, message_id: str) -> None:
        imap = self._ensure_connected()
        imap.store(message_id, "+FLAGS", "\\Seen")
        logger.debug("Marked message %s as read", message_id)
