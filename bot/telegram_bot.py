"""Telegram bot interface for NutriAgent."""
from __future__ import annotations

import logging
from functools import wraps
from typing import Callable

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logger = logging.getLogger(__name__)


def _get_settings():
    from config.settings import settings
    return settings


# ── auth decorator ────────────────────────────────────────────────────────────


def allowed_only(func: Callable) -> Callable:
    """Reject messages from users not in TELEGRAM_ALLOWED_USERS."""

    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        s = _get_settings()
        user_id = update.effective_user.id if update.effective_user else None
        if s.TELEGRAM_ALLOWED_USERS and user_id not in s.TELEGRAM_ALLOWED_USERS:
            logger.warning("Rejected Telegram user %s", user_id)
            await update.message.reply_text("⛔ Access denied.")
            return
        await func(update, context)

    return wrapper


# ── helpers ───────────────────────────────────────────────────────────────────


def _fmt_sources(sources: list[dict]) -> str:
    if not sources:
        return ""
    lines = ["\n\n*Sources:*"]
    for i, src in enumerate(sources[:5], 1):
        ts = src.get("timestamp", "")[:10]
        label = src.get("source", "?")
        ticker = src.get("ticker") or ""
        score = src.get("score", 0)
        lines.append(f"{i}\\. `{label}` {ticker} {ts} \\(score: {score:.3f}\\)")
    return "\n".join(lines)


def _escape_md(text: str) -> str:
    """Escape Telegram MarkdownV2 special characters."""
    specials = r"\_*[]()~`>#+-=|{}.!"
    for c in specials:
        text = text.replace(c, f"\\{c}")
    return text


# ── command handlers ──────────────────────────────────────────────────────────


@allowed_only
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "👋 *NutriAgent* — Investment Research Co-pilot\n\n"
        "Commands:\n"
        "/query <question> — Ask anything\n"
        "/status — System status\n"
        "/ingest — Trigger email + news ingestion\n",
        parse_mode=ParseMode.MARKDOWN,
    )


@allowed_only
async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        from pipeline.vector_store import get_vector_store

        store = get_vector_store()
        doc_count = store.count()

        from pipeline.embedder import get_embedder

        embedder = await get_embedder()
        backend = embedder.backend

        text = (
            f"✅ *NutriAgent Status*\n\n"
            f"📚 Documents in ChromaDB: `{doc_count}`\n"
            f"🧠 Embedder backend: `{backend}`\n"
        )
    except Exception as exc:
        text = f"❌ Status check failed: {exc}"

    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


@allowed_only
async def cmd_ingest(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("⏳ Starting ingestion cycle...")

    results = []
    # Email
    try:
        from collectors.email_collector import ingest_emails

        r = await ingest_emails()
        results.append(f"📧 Email: {r['ingested']} ingested, {r['errors']} errors")
    except Exception as exc:
        results.append(f"📧 Email: ❌ {exc}")

    # News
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
            except Exception:
                pass
        results.append(f"📰 News: {n_ok}/{len(items)} items ingested")
    except Exception as exc:
        results.append(f"📰 News: ❌ {exc}")

    summary = "\n".join(results)
    await update.message.reply_text(f"✅ *Ingestion complete*\n\n{summary}", parse_mode=ParseMode.MARKDOWN)


@allowed_only
async def cmd_query(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text(
            "Usage: /query <your question>\n"
            "Example: /query What is the narrative for UMG this week?"
        )
        return

    question = " ".join(context.args)
    await update.message.reply_text(f"🔍 Researching: _{question}_", parse_mode=ParseMode.MARKDOWN)

    try:
        from agents.narrative_agent import answer_question

        result = await answer_question(question=question)

        sentiment_emoji = {"bullish": "🟢", "bearish": "🔴", "neutral": "🟡"}.get(
            result.sentiment, "⚪"
        )
        confidence_pct = round(result.confidence * 100)

        reply = (
            f"*Question:* {_escape_md(question)}\n\n"
            f"*Analysis:*\n{_escape_md(result.narrative[:1500])}\n\n"
            f"{sentiment_emoji} *Sentiment:* {result.sentiment} "
            f"\\(confidence: {confidence_pct}%\\)\n"
            f"🤖 *Model:* `{_escape_md(result.model_used)}`"
        )
        reply += _fmt_sources(result.sources)

        # Telegram has 4096 char limit
        if len(reply) > 4000:
            reply = reply[:3990] + "\\.\\.\\."

        await update.message.reply_text(reply, parse_mode=ParseMode.MARKDOWN_V2)

    except Exception as exc:
        logger.exception("Query error: %s", exc)
        await update.message.reply_text(f"❌ Error: {exc}")


@allowed_only
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle plain text messages as queries."""
    if not update.message or not update.message.text:
        return
    text = update.message.text.strip()
    if not text:
        return

    # Treat as a query
    context.args = text.split()
    await cmd_query(update, context)


# ── main ──────────────────────────────────────────────────────────────────────


def build_application() -> Application:
    s = _get_settings()
    if not s.TELEGRAM_BOT_TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN is not set in .env")

    app = Application.builder().token(s.TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("ingest", cmd_ingest))
    app.add_handler(CommandHandler("query", cmd_query))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    return app


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    application = build_application()
    logger.info("NutriAgent Telegram bot starting (polling)")
    application.run_polling()


if __name__ == "__main__":
    main()
