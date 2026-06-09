"""Sentiment agent — classifies text as bullish/bearish/neutral using Ollama local model."""
from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

logger = logging.getLogger(__name__)


def _get_settings():
    from config.settings import settings
    return settings


@dataclass
class SentimentResult:
    label: str              # bullish | bearish | neutral
    score: float            # 0.0 – 1.0
    reasoning: str
    model_used: str


_SENTIMENT_SYSTEM_PROMPT = (
    "You are a financial sentiment classifier. "
    "Classify the given text as BULLISH, BEARISH, or NEUTRAL for the mentioned asset or market. "
    "Reply in this exact format:\n"
    "LABEL: <BULLISH|BEARISH|NEUTRAL>\n"
    "SCORE: <0.0-1.0>\n"
    "REASON: <one sentence>\n"
    "Do not add any other text."
)


async def classify_sentiment(
    text: str,
    ticker: str | None = None,
) -> SentimentResult:
    """Classify sentiment using local Ollama model.

    Falls back to simple keyword heuristic if Ollama is unavailable.
    """
    s = _get_settings()

    prompt = (
        f"Asset: {ticker or 'general market'}\n\n"
        f"Text to classify:\n{text[:800]}"
    )

    # Try Ollama first (local, free)
    ollama_model = await _pick_sentiment_model()
    if ollama_model:
        try:
            raw = await _call_ollama_sentiment(prompt, ollama_model, s)
            result = _parse_sentiment_response(raw)
            result.model_used = f"ollama:{ollama_model}"
            return result
        except Exception as exc:
            logger.warning("Ollama sentiment failed: %s", exc)

    # Fallback: simple keyword heuristic (no API needed)
    return _heuristic_sentiment(text)


async def _pick_sentiment_model() -> str | None:
    """Return the best Ollama model for sentiment classification, or None."""
    s = _get_settings()
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(f"{s.OLLAMA_BASE_URL}/api/tags")
            model_names = " ".join(m["name"] for m in resp.json().get("models", []))
        # Prefer fast small model for sentiment
        for model in ["mistral-nemo:12b", "llama3.2:3b", s.OLLAMA_MODEL, s.OLLAMA_FALLBACK_MODEL]:
            if model.split(":")[0] in model_names:
                return model
    except Exception:
        pass
    return None


async def _call_ollama_sentiment(prompt: str, model: str, s) -> str:
    payload = {
        "model": model,
        "system": _SENTIMENT_SYSTEM_PROMPT,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0},
    }
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(f"{s.OLLAMA_BASE_URL}/api/generate", json=payload)
        resp.raise_for_status()
        return resp.json().get("response", "")


def _parse_sentiment_response(raw: str) -> SentimentResult:
    label = "neutral"
    score = 0.5
    reason = ""

    for line in raw.strip().splitlines():
        line_lower = line.lower()
        if line_lower.startswith("label:"):
            val = line.split(":", 1)[1].strip().lower()
            if "bullish" in val:
                label = "bullish"
            elif "bearish" in val:
                label = "bearish"
            else:
                label = "neutral"
        elif line_lower.startswith("score:"):
            try:
                score = float(line.split(":", 1)[1].strip())
            except ValueError:
                score = 0.5
        elif line_lower.startswith("reason:"):
            reason = line.split(":", 1)[1].strip()

    return SentimentResult(label=label, score=score, reasoning=reason, model_used="")


def _heuristic_sentiment(text: str) -> SentimentResult:
    """Simple keyword-based heuristic when no LLM is available."""
    text_lower = text.lower()
    bullish_kw = [
        "beat", "exceed", "outperform", "strong", "growth", "rally",
        "upgrade", "buy", "positive", "record", "surge", "gain",
    ]
    bearish_kw = [
        "miss", "disappointing", "downgrade", "sell", "negative",
        "decline", "drop", "cut", "loss", "weak", "risk", "concern",
    ]
    bull = sum(text_lower.count(kw) for kw in bullish_kw)
    bear = sum(text_lower.count(kw) for kw in bearish_kw)

    if bull > bear:
        score = min(0.5 + (bull - bear) * 0.05, 0.95)
        return SentimentResult(
            label="bullish", score=score,
            reasoning="Keyword heuristic: positive signals outweigh negative.",
            model_used="heuristic",
        )
    if bear > bull:
        score = min(0.5 + (bear - bull) * 0.05, 0.95)
        return SentimentResult(
            label="bearish", score=score,
            reasoning="Keyword heuristic: negative signals outweigh positive.",
            model_used="heuristic",
        )
    return SentimentResult(
        label="neutral", score=0.5,
        reasoning="Keyword heuristic: no dominant sentiment signal.",
        model_used="heuristic",
    )
