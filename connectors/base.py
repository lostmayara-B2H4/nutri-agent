"""Abstract base for all email connectors + EmailMessage dataclass."""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from config.settings import Settings


@dataclass
class EmailMessage:
    """Normalised email message returned by any connector."""

    id: str
    subject: str
    body: str                       # truncated to 300 chars at connector level
    sender: str
    date: datetime
    folder: str
    raw_body: str = field(default="", repr=False)  # full body stored in data lake


class AbstractEmailConnector(abc.ABC):
    """Pluggable email connector interface.

    Implementations must handle their own auth/session management.
    All methods that perform I/O should raise ConnectionError on
    unrecoverable failures so callers can apply retry logic.
    """

    @abc.abstractmethod
    def connect(self) -> None:
        """Establish a connection / authenticate."""

    @abc.abstractmethod
    def disconnect(self) -> None:
        """Close the connection cleanly."""

    @abc.abstractmethod
    def fetch_unread(
        self, folder: str = "INBOX", limit: int = 50
    ) -> list[EmailMessage]:
        """Return up to *limit* unread messages from *folder*."""

    @abc.abstractmethod
    def mark_read(self, message_id: str) -> None:
        """Mark a message as read so it is not fetched again."""

    @abc.abstractmethod
    def list_folders(self) -> list[str]:
        """Return a list of available folder/label names."""

    # ── context manager support ───────────────────────────────────────────────

    def __enter__(self) -> "AbstractEmailConnector":
        self.connect()
        return self

    def __exit__(self, *_: object) -> None:
        self.disconnect()


def get_connector(settings: "Settings") -> AbstractEmailConnector:
    """Factory — returns the correct connector based on EMAIL_CONNECTOR setting."""
    connector_type = settings.EMAIL_CONNECTOR.lower()

    if connector_type == "imap":
        from connectors.imap import ImapConnector
        return ImapConnector(settings)
    elif connector_type == "gmail":
        from connectors.gmail import GmailConnector
        return GmailConnector(settings)
    elif connector_type == "outlook":
        from connectors.outlook import OutlookConnector
        return OutlookConnector(settings)
    else:
        raise ValueError(
            f"Unknown EMAIL_CONNECTOR: '{connector_type}'. "
            "Valid options: imap | gmail | outlook"
        )
