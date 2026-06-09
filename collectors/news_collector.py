"""News collector: Yahoo Finance (yfinance) primary + Alpha Vantage fallback."""
from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from collectors.base import AbstractCollector, CollectedItem

logger = logging.getLogger(__name__)


def _get_settings():
    from config.settings import settings
    return settings


def _make_id(ticker: str, title: str) -> str:
    h = hashlib.md5(f"{ticker}:{title}".encode()).hexdigest()[:12]
    return f"news-{ticker}-{h}"


class NewsCollector(AbstractCollector):
    """Collect news headlines for configured tickers.

    Level 1: yfinance
    Level 2: Alpha Vantage (if API key provided)
    Level 3: empty list (graceful degradation)
    """

    async def _collect_primary(self) -> list[CollectedItem]:
        import yfinance as yf

        s = _get_settings()
        items: list[CollectedItem] = []

        for ticker in s.TICKERS:
            try:
                t = yf.Ticker(ticker)
                news = t.news or []
                logger.info("yfinance: %d news items for %s", len(news), ticker)

                for article in news:
                    title = article.get("title", "")
                    if not title:
                        continue

                    # yfinance news timestamp is Unix epoch
                    ts = article.get("providerPublishTime") or article.get("publishedAt")
                    if ts:
                        pub = datetime.fromtimestamp(ts, tz=timezone.utc)
                    else:
                        pub = datetime.now(tz=timezone.utc)

                    text = article.get("summary") or title
                    url = article.get("link", "")

                    # Category heuristic based on ticker mapping
                    category = _ticker_to_category(ticker, s)

                    items.append(
                        CollectedItem(
                            id=_make_id(ticker, title),
                            title=title,
                            text=text[:1000],
                            source="yahoo_finance",
                            url=url,
                            ticker=ticker,
                            category=category,
                            published_at=pub,
                            metadata={"provider": article.get("publisher", "")},
                        )
                    )
            except Exception as exc:
                logger.warning("yfinance error for %s: %s", ticker, exc)
                continue

        return items

    async def _collect_fallback(self) -> list[CollectedItem]:
        """Alpha Vantage NEWS_SENTIMENT endpoint."""
        s = _get_settings()
        if not s.ALPHA_VANTAGE_API_KEY:
            raise ValueError("ALPHA_VANTAGE_API_KEY not set — cannot use fallback")

        import httpx

        items: list[CollectedItem] = []
        async with httpx.AsyncClient(timeout=15.0) as client:
            for ticker in s.TICKERS:
                # Alpha Vantage uses US-style tickers
                av_ticker = ticker.split(".")[0]
                url = (
                    "https://www.alphavantage.co/query"
                    f"?function=NEWS_SENTIMENT&tickers={av_ticker}"
                    f"&limit=20&apikey={s.ALPHA_VANTAGE_API_KEY}"
                )
                try:
                    resp = await client.get(url)
                    data = resp.json()
                    feed = data.get("feed", [])
                    logger.info("AlphaVantage: %d items for %s", len(feed), ticker)

                    for article in feed:
                        title = article.get("title", "")
                        if not title:
                            continue
                        ts_str = article.get("time_published", "")
                        try:
                            pub = datetime.strptime(ts_str, "%Y%m%dT%H%M%S").replace(
                                tzinfo=timezone.utc
                            )
                        except Exception:
                            pub = datetime.now(tz=timezone.utc)

                        category = _ticker_to_category(ticker, s)
                        items.append(
                            CollectedItem(
                                id=_make_id(ticker, title),
                                title=title,
                                text=article.get("summary", title)[:1000],
                                source="alpha_vantage",
                                url=article.get("url", ""),
                                ticker=ticker,
                                category=category,
                                published_at=pub,
                                metadata={"source": article.get("source", "")},
                            )
                        )
                except Exception as exc:
                    logger.warning("AlphaVantage error for %s: %s", ticker, exc)
                    continue

        return items

    async def _collect_emergency(self) -> list[CollectedItem]:
        logger.warning("NewsCollector: all sources failed, returning empty")
        return []


def _ticker_to_category(ticker: str, settings: Any) -> str:
    """Map ticker to category. Check settings.TICKERS order for piloto_ativo1/2."""
    tickers = settings.TICKERS
    if len(tickers) > 0 and ticker == tickers[0]:
        return "piloto_ativo1"
    if len(tickers) > 1 and ticker == tickers[1]:
        return "piloto_ativo2"
    return "equity_research"
