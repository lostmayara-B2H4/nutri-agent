"""Email collector — reads from connector, classifies, embeds, and stores."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from collectors.base import AbstractCollector, CollectedItem
from connectors.base import EmailMessage, get_connector

logger = logging.getLogger(__name__)


def _get_settings():
    from config.settings import settings
    return settings


async def classify_email(email_msg: EmailMessage) -> str:
    """Classify an email into one of the 7 categories using GPT-4o-mini.

    Returns the category string (lowercase, underscore-separated).
    Falls back to 'triagem' if classification fails.
    """
    s = _get_settings()

    if not s.OPENAI_API_KEY:
        logger.warning("OPENAI_API_KEY not set — defaulting to 'triagem'")
        return "triagem"

    prompt = (
        f"Classify this email into exactly one category.\n"
        f"Categories: {', '.join(s.EMAIL_CATEGORIES)}\n"
        f"Subject: {email_msg.subject}\n"
        f"Body: {email_msg.body[:300]}\n"
        f"Reply with ONLY the category name, nothing else."
    )

    try:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=s.OPENAI_API_KEY)
        response = await client.chat.completions.create(
            model=s.OPENAI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an email classifier for an investment research system. "
                        "Respond with exactly one category name, no punctuation, no explanation."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0,
            max_tokens=20,
        )
        raw = response.choices[0].message.content or ""
        category = raw.strip().lower().replace(" ", "_")

        if category in s.EMAIL_CATEGORIES:
            return category

        # Try fuzzy match
        for cat in s.EMAIL_CATEGORIES:
            if cat in category or category in cat:
                return cat

        logger.warning("Unrecognised category '%s' — using triagem", category)
        return "triagem"

    except Exception as exc:
        logger.error("Email classification failed: %s — using triagem", exc)
        return "triagem"


class EmailCollector(AbstractCollector):
    """Collect and classify unread emails from the configured connector."""

    def __init__(self) -> None:
        super().__init__()
        self._settings = _get_settings()

    async def _collect_primary(self) -> list[CollectedItem]:
        s = self._settings
        connector = get_connector(s)
        items: list[CollectedItem] = []

        with connector:
            emails = connector.fetch_unread(folder=s.IMAP_FOLDER, limit=50)
            logger.info("EmailCollector: fetched %d unread emails", len(emails))

            for email_msg in emails:
                try:
                    category = await classify_email(email_msg)

                    doc_id = f"email-{email_msg.id}-{uuid.uuid4().hex[:8]}"
                    text = f"Subject: {email_msg.subject}\n\n{email_msg.raw_body or email_msg.body}"

                    item = CollectedItem(
                        id=doc_id,
                        title=email_msg.subject,
                        text=text[:2000],
                        source="email",
                        url="",
                        ticker=None,
                        category=category,
                        published_at=email_msg.date
                        if email_msg.date.tzinfo
                        else email_msg.date.replace(tzinfo=timezone.utc),
                        metadata={
                            "sender": email_msg.sender,
                            "folder": email_msg.folder,
                            "email_id": email_msg.id,
                        },
                    )
                    items.append(item)

                    # Mark as read immediately after successful processing
                    try:
                        connector.mark_read(email_msg.id)
                    except Exception as exc:
                        logger.warning("Could not mark email %s as read: %s", email_msg.id, exc)

                except Exception as exc:
                    logger.error("Error processing email id=%s: %s", email_msg.id, exc)
                    continue

        return items

    async def _collect_fallback(self) -> list[CollectedItem]:
        """Try IMAP directly even if the configured connector failed."""
        logger.warning("EmailCollector: trying IMAP fallback")
        from connectors.imap import ImapConnector
        s = self._settings
        connector = ImapConnector(s)
        items: list[CollectedItem] = []
        with connector:
            emails = connector.fetch_unread(folder="INBOX", limit=20)
            for email_msg in emails:
                category = await classify_email(email_msg)
                doc_id = f"email-fb-{email_msg.id}"
                text = f"Subject: {email_msg.subject}\n\n{email_msg.body}"
                items.append(
                    CollectedItem(
                        id=doc_id,
                        title=email_msg.subject,
                        text=text,
                        source="email_fallback",
                        url="",
                        ticker=None,
                        category=category,
                        published_at=email_msg.date.replace(tzinfo=timezone.utc)
                        if not email_msg.date.tzinfo
                        else email_msg.date,
                        metadata={"sender": email_msg.sender},
                    )
                )
        return items


async def ingest_emails() -> dict:
    """Top-level ingestion function called by scheduler and API."""
    from pipeline.data_lake import get_data_lake
    from pipeline.embedder import get_embedder
    from pipeline.vector_store import get_vector_store

    collector = EmailCollector()
    items = await collector.collect()

    if not items:
        return {"ingested": 0, "errors": 0}

    embedder = await get_embedder()
    store = get_vector_store()
    lake = get_data_lake()

    ingested = 0
    errors = 0

    for item in items:
        try:
            doc = {
                "id": item.id,
                "text": item.text,
                "source": item.source,
                "ticker": item.ticker,
                "category": item.category,
                "timestamp": item.published_at.isoformat(),
                "metadata": item.metadata,
            }
            # Store raw in data lake
            lake.store(doc)
            # Embed and upsert into vector store
            embedding = embedder.embed_document(doc)
            store.add_document(doc, embedding)
            ingested += 1
        except Exception as exc:
            logger.error("Error ingesting item %s: %s", item.id, exc)
            errors += 1

    logger.info("Email ingestion complete: %d ingested, %d errors", ingested, errors)
    return {"ingested": ingested, "errors": errors}
