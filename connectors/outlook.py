"""Microsoft Outlook connector via Microsoft Graph API (MSAL).

Stub implementation — full auth + Graph API calls.
Requires: pip install msal requests
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import TYPE_CHECKING

from connectors.base import AbstractEmailConnector, EmailMessage

if TYPE_CHECKING:
    from config.settings import Settings

logger = logging.getLogger(__name__)

_GRAPH_BASE = "https://graph.microsoft.com/v1.0"


class OutlookConnector(AbstractEmailConnector):
    """Microsoft Graph API connector for Outlook / M365.

    Required env vars:
        MS_GRAPH_TENANT_ID, MS_GRAPH_CLIENT_ID, MS_GRAPH_CLIENT_SECRET
    """

    def __init__(self, settings: "Settings") -> None:
        self._tenant_id = settings.MS_GRAPH_TENANT_ID
        self._client_id = settings.MS_GRAPH_CLIENT_ID
        self._client_secret = settings.MS_GRAPH_CLIENT_SECRET
        self._token: str | None = None

    def connect(self) -> None:
        try:
            import msal
        except ImportError as exc:
            raise ImportError(
                "Outlook connector requires msal. Run: pip install msal"
            ) from exc

        authority = f"https://login.microsoftonline.com/{self._tenant_id}"
        app = msal.ConfidentialClientApplication(
            self._client_id,
            authority=authority,
            client_credential=self._client_secret,
        )
        result = app.acquire_token_for_client(
            scopes=["https://graph.microsoft.com/.default"]
        )
        if "access_token" not in result:
            raise ConnectionError(
                f"MSAL token acquisition failed: {result.get('error_description')}"
            )
        self._token = result["access_token"]
        logger.info("Outlook/Graph connector authenticated OK")

    def disconnect(self) -> None:
        self._token = None

    def _headers(self) -> dict[str, str]:
        if not self._token:
            raise ConnectionError("Not connected — call connect() first")
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }

    def list_folders(self) -> list[str]:
        import requests

        resp = requests.get(
            f"{_GRAPH_BASE}/me/mailFolders",
            headers=self._headers(),
            timeout=10,
        )
        resp.raise_for_status()
        return [f["displayName"] for f in resp.json().get("value", [])]

    def fetch_unread(
        self, folder: str = "INBOX", limit: int = 50
    ) -> list[EmailMessage]:
        import requests

        params = {
            "$filter": "isRead eq false",
            "$top": str(limit),
            "$orderby": "receivedDateTime desc",
        }
        resp = requests.get(
            f"{_GRAPH_BASE}/me/mailFolders/{folder}/messages",
            headers=self._headers(),
            params=params,
            timeout=15,
        )
        resp.raise_for_status()

        messages: list[EmailMessage] = []
        for item in resp.json().get("value", []):
            try:
                raw_body = item.get("body", {}).get("content", "")
                # Strip HTML tags simply
                import re
                raw_body = re.sub(r"<[^>]+>", " ", raw_body)
                raw_body = re.sub(r"\s+", " ", raw_body).strip()
                body = raw_body[:300]

                date = datetime.fromisoformat(
                    item["receivedDateTime"].replace("Z", "+00:00")
                )
                messages.append(
                    EmailMessage(
                        id=item["id"],
                        subject=item.get("subject", ""),
                        body=body,
                        sender=item.get("from", {})
                        .get("emailAddress", {})
                        .get("address", ""),
                        date=date,
                        folder=folder,
                        raw_body=raw_body,
                    )
                )
            except Exception as exc:
                logger.warning("Error parsing Outlook message: %s", exc)
                continue

        return messages

    def mark_read(self, message_id: str) -> None:
        import requests

        resp = requests.patch(
            f"{_GRAPH_BASE}/me/messages/{message_id}",
            headers=self._headers(),
            json={"isRead": True},
            timeout=10,
        )
        resp.raise_for_status()
        logger.debug("Marked Outlook message %s as read", message_id)
