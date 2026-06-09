"""Gmail connector using OAuth2 via google-auth."""
from __future__ import annotations

import base64
import logging
from datetime import datetime
from typing import TYPE_CHECKING

from connectors.base import AbstractEmailConnector, EmailMessage

if TYPE_CHECKING:
    from config.settings import Settings

logger = logging.getLogger(__name__)


class GmailConnector(AbstractEmailConnector):
    """Gmail via Google API (OAuth2).

    Requires:
        - GMAIL_CREDENTIALS_FILE (downloaded from Google Cloud Console)
        - GMAIL_TOKEN_FILE (auto-generated on first run)

    Install extra deps:
        pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client
    """

    SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]

    def __init__(self, settings: "Settings") -> None:
        self._credentials_file = settings.GMAIL_CREDENTIALS_FILE
        self._token_file = settings.GMAIL_TOKEN_FILE
        self._service: object | None = None

    def connect(self) -> None:
        try:
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from google_auth_oauthlib.flow import InstalledAppFlow
            from googleapiclient.discovery import build
        except ImportError as exc:
            raise ImportError(
                "Gmail connector requires google-auth packages. "
                "Run: pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client"
            ) from exc

        import os

        creds = None
        if os.path.exists(self._token_file):
            creds = Credentials.from_authorized_user_file(self._token_file, self.SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    self._credentials_file, self.SCOPES
                )
                creds = flow.run_local_server(port=0)
            with open(self._token_file, "w") as token:
                token.write(creds.to_json())

        self._service = build("gmail", "v1", credentials=creds)
        logger.info("Gmail connector authenticated OK")

    def disconnect(self) -> None:
        self._service = None

    def list_folders(self) -> list[str]:
        if self._service is None:
            raise ConnectionError("Not connected")
        result = self._service.users().labels().list(userId="me").execute()  # type: ignore[attr-defined]
        return [label["name"] for label in result.get("labels", [])]

    def fetch_unread(
        self, folder: str = "INBOX", limit: int = 50
    ) -> list[EmailMessage]:
        if self._service is None:
            raise ConnectionError("Not connected")

        query = f"label:{folder} is:unread"
        result = (
            self._service.users()  # type: ignore[attr-defined]
            .messages()
            .list(userId="me", q=query, maxResults=limit)
            .execute()
        )
        raw_messages = result.get("messages", [])

        messages: list[EmailMessage] = []
        for item in raw_messages:
            msg_id = item["id"]
            try:
                msg = (
                    self._service.users()  # type: ignore[attr-defined]
                    .messages()
                    .get(userId="me", id=msg_id, format="full")
                    .execute()
                )
                headers = {h["name"]: h["value"] for h in msg["payload"]["headers"]}
                subject = headers.get("Subject", "")
                sender = headers.get("From", "")
                date_str = headers.get("Date", "")
                try:
                    from email.utils import parsedate_to_datetime
                    date = parsedate_to_datetime(date_str)
                except Exception:
                    date = datetime.utcnow()

                # Extract body
                raw_body = _extract_gmail_body(msg["payload"])
                body = raw_body[:300]

                messages.append(
                    EmailMessage(
                        id=msg_id,
                        subject=subject,
                        body=body,
                        sender=sender,
                        date=date,
                        folder=folder,
                        raw_body=raw_body,
                    )
                )
            except Exception as exc:
                logger.warning("Error fetching Gmail message %s: %s", msg_id, exc)
                continue

        return messages

    def mark_read(self, message_id: str) -> None:
        if self._service is None:
            raise ConnectionError("Not connected")
        self._service.users().messages().modify(  # type: ignore[attr-defined]
            userId="me",
            id=message_id,
            body={"removeLabelIds": ["UNREAD"]},
        ).execute()
        logger.debug("Marked Gmail message %s as read", message_id)


def _extract_gmail_body(payload: dict) -> str:
    """Recursively extract plain-text body from Gmail message payload."""
    if payload.get("mimeType") == "text/plain":
        data = payload.get("body", {}).get("data", "")
        return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")

    for part in payload.get("parts", []):
        result = _extract_gmail_body(part)
        if result:
            return result
    return ""
