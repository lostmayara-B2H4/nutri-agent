"""APScheduler jobs — email ingestion, news collection, vacuum."""
from __future__ import annotations

import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger(__name__)


def _get_settings():
    from config.settings import settings
    return settings


# ── job functions ─────────────────────────────────────────────────────────────


async def job_ingest_emails() -> None:
    """Fetch and ingest unread emails."""
    logger.info("Scheduler: starting email ingestion job")
    try:
        from collectors.email_collector import ingest_emails
        result = await ingest_emails()
        logger.info("Scheduler email job done: %s", result)
    except Exception as exc:
        logger.error("Email ingestion job failed: %s", exc)


async def job_collect_news() -> None:
    """Fetch and ingest news for all configured tickers."""
    logger.info("Scheduler: starting news collection job")
    try:
        from collectors.news_collector import NewsCollector
        from pipeline.data_lake import get_data_lake
        from pipeline.embedder import get_embedder
        from pipeline.vector_store import get_vector_store

        collector = NewsCollector()
        items = await collector.collect()

        embedder = await get_embedder()
        store = get_vector_store()
        lake = get_data_lake()

        n_ok = 0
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
                lake.store(doc)
                embedding = embedder.embed_document(doc)
                store.add_document(doc, embedding)
                n_ok += 1
            except Exception as exc:
                logger.warning("News item ingest error: %s", exc)

        logger.info("Scheduler news job done: %d/%d items", n_ok, len(items))
    except Exception as exc:
        logger.error("News collection job failed: %s", exc)


async def job_vacuum_chromadb() -> None:
    """Archive and delete expired ChromaDB documents."""
    logger.info("Scheduler: starting ChromaDB vacuum job")
    try:
        from pipeline.vacuum_job import run_vacuum
        summary = await run_vacuum()
        logger.info("Scheduler vacuum job done: %s", summary)
    except Exception as exc:
        logger.error("Vacuum job failed: %s", exc)


# ── scheduler factory ─────────────────────────────────────────────────────────


def build_scheduler() -> AsyncIOScheduler:
    """Build and configure the APScheduler instance."""
    s = _get_settings()
    scheduler = AsyncIOScheduler(timezone="UTC")

    # Email ingestion: every EMAIL_POLL_INTERVAL_SECONDS (default 5 min)
    scheduler.add_job(
        job_ingest_emails,
        trigger=IntervalTrigger(seconds=s.EMAIL_POLL_INTERVAL_SECONDS),
        id="ingest_emails",
        name="Email ingestion",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # News collection: every NEWS_POLL_INTERVAL_SECONDS (default 15 min)
    scheduler.add_job(
        job_collect_news,
        trigger=IntervalTrigger(seconds=s.NEWS_POLL_INTERVAL_SECONDS),
        id="collect_news",
        name="News collection",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # Vacuum: weekly on Sunday at 02:00 UTC
    scheduler.add_job(
        job_vacuum_chromadb,
        trigger=CronTrigger(day_of_week="sun", hour=2, minute=0),
        id="vacuum_chroma",
        name="ChromaDB vacuum",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    return scheduler


async def run_scheduler() -> None:
    """Start the scheduler and keep it running."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    scheduler = build_scheduler()
    scheduler.start()
    logger.info(
        "Scheduler started. Jobs: %s",
        [j.name for j in scheduler.get_jobs()],
    )
    try:
        while True:
            await asyncio.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        logger.info("Scheduler stopped")


if __name__ == "__main__":
    asyncio.run(run_scheduler())
