"""Complexity-based query router.

Low / Medium  → Ollama only
High / Critical → Ollama summarise + OpenAI synthesise
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import httpx

logger = logging.getLogger(__name__)


def _get_settings():
    from config.settings import settings
    return settings


class Complexity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class AgentResponse:
    narrative: str
    sentiment: str          # bullish | bearish | neutral
    evidence: list[str]     # source snippets used
    confidence: float       # 0.0 – 1.0
    model_used: str
    complexity: Complexity
    metadata: dict = field(default_factory=dict)


async def check_ollama_available() -> bool:
    s = _get_settings()
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{s.OLLAMA_BASE_URL}/api/tags")
            data = resp.json()
            model_names = " ".join(m["name"] for m in data.get("models", []))
            primary = s.OLLAMA_MODEL.split(":")[0]
            if primary in model_names:
                return True
            # Try fallback model
            fallback = s.OLLAMA_FALLBACK_MODEL.split(":")[0]
            return fallback in model_names
    except Exception:
        return False


def _pick_ollama_model() -> str:
    """Return the best available Ollama model synchronously (best-effort)."""
    import asyncio
    try:
        import httpx as _httpx
        s = _get_settings()
        resp = _httpx.get(f"{s.OLLAMA_BASE_URL}/api/tags", timeout=2.0)
        data = resp.json()
        model_names = " ".join(m["name"] for m in data.get("models", []))
        primary = s.OLLAMA_MODEL.split(":")[0]
        if primary in model_names:
            return s.OLLAMA_MODEL
        fallback = s.OLLAMA_FALLBACK_MODEL.split(":")[0]
        if fallback in model_names:
            return s.OLLAMA_FALLBACK_MODEL
    except Exception:
        pass
    return _get_settings().OLLAMA_MODEL


def _classify_complexity(query: str, docs: list) -> Complexity:
    """Heuristic complexity classifier."""
    q = query.lower()

    # Critical keywords
    critical_kw = [
        "correlate", "correlacione", "price action", "causality", "direção",
        "trade", "comprar", "vender", "buy", "sell", "recomend",
    ]
    if any(kw in q for kw in critical_kw):
        return Complexity.CRITICAL

    # High complexity keywords
    high_kw = [
        "narrative", "narrativa", "scenario", "cenário", "predominant",
        "synthesize", "sintetize", "outlook", "perspective", "why",
        "porque", "explain", "explique",
    ]
    if any(kw in q for kw in high_kw) or len(docs) > 5:
        return Complexity.HIGH

    # Low complexity keywords
    low_kw = [
        "quantos", "how many", "count", "list", "listar", "quando", "when",
        "who", "quem",
    ]
    if any(kw in q for kw in low_kw):
        return Complexity.LOW

    return Complexity.MEDIUM


async def _call_ollama(prompt: str, model: str) -> str:
    """Call Ollama /api/generate."""
    s = _get_settings()
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.3},
    }
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(f"{s.OLLAMA_BASE_URL}/api/generate", json=payload)
        resp.raise_for_status()
        return resp.json().get("response", "")


async def _call_openai(prompt: str) -> str:
    """Call OpenAI chat completions."""
    s = _get_settings()
    from openai import AsyncOpenAI
    client = AsyncOpenAI(api_key=s.OPENAI_API_KEY)
    resp = await client.chat.completions.create(
        model=s.OPENAI_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an expert investment research analyst. "
                    "Synthesize the provided summaries into a coherent, structured narrative. "
                    "Be factual, cite specific evidence, and note uncertainty clearly."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=800,
    )
    return resp.choices[0].message.content or ""


def _build_context(docs: list) -> str:
    """Build a compact context string from search results."""
    parts = []
    for i, doc in enumerate(docs[:8], 1):
        if hasattr(doc, "text"):
            text = doc.text[:400]
            source = doc.source
            ts = doc.timestamp.strftime("%Y-%m-%d") if hasattr(doc.timestamp, "strftime") else ""
        elif isinstance(doc, dict):
            text = doc.get("text", "")[:400]
            source = doc.get("source", "")
            ts = doc.get("timestamp", "")[:10]
        else:
            text = str(doc)[:400]
            source = ""
            ts = ""
        parts.append(f"[{i}] ({source} {ts})\n{text}")
    return "\n\n".join(parts)


async def route_query(query: str, docs: list) -> AgentResponse:
    """Route a query to the appropriate LLM pipeline."""
    s = _get_settings()
    complexity = _classify_complexity(query, docs)
    context = _build_context(docs)
    evidence = [
        (doc.text[:200] if hasattr(doc, "text") else str(doc)[:200])
        for doc in docs[:5]
    ]

    ollama_ok = await check_ollama_available()
    openai_ok = bool(s.OPENAI_API_KEY)

    if complexity in (Complexity.LOW, Complexity.MEDIUM):
        # Local only
        if ollama_ok:
            model = _pick_ollama_model()
            prompt = (
                f"Question: {query}\n\n"
                f"Context:\n{context}\n\n"
                f"Answer concisely with evidence from the context. "
                f"End with: SENTIMENT: bullish|bearish|neutral"
            )
            try:
                raw = await _call_ollama(prompt, model)
                sentiment = _extract_sentiment(raw)
                return AgentResponse(
                    narrative=raw,
                    sentiment=sentiment,
                    evidence=evidence,
                    confidence=0.7,
                    model_used=f"ollama:{model}",
                    complexity=complexity,
                )
            except Exception as exc:
                logger.warning("Ollama call failed: %s — falling back to OpenAI", exc)

        if openai_ok:
            narrative = await _call_openai(
                f"Question: {query}\n\nContext:\n{context}"
            )
            return AgentResponse(
                narrative=narrative,
                sentiment=_extract_sentiment(narrative),
                evidence=evidence,
                confidence=0.75,
                model_used=f"openai:{s.OPENAI_MODEL}",
                complexity=complexity,
            )

        return _no_backend_response(query, complexity, evidence)

    # HIGH / CRITICAL — two-step: Ollama summarise → OpenAI synthesise
    summarised_context = context  # default if Ollama unavailable

    if ollama_ok:
        model = _pick_ollama_model()
        summarise_prompt = (
            f"Summarize each of the following documents in 2-3 sentences. "
            f"Extract key facts, metrics, and sentiment signals.\n\n"
            f"{context}"
        )
        try:
            summarised_context = await _call_ollama(summarise_prompt, model)
            logger.info("Ollama summarisation complete (%d chars)", len(summarised_context))
        except Exception as exc:
            logger.warning("Ollama summarisation failed: %s", exc)

    if openai_ok:
        synth_prompt = (
            f"Question: {query}\n\n"
            f"Summarized evidence:\n{summarised_context}\n\n"
            f"Provide a structured investment analysis narrative with:\n"
            f"1. Key findings\n"
            f"2. Market sentiment (bullish/bearish/neutral)\n"
            f"3. Confidence level\n"
            f"4. Caveats or uncertainty\n"
            f"End with: SENTIMENT: bullish|bearish|neutral"
        )
        narrative = await _call_openai(synth_prompt)
        model_used = (
            f"ollama:{_pick_ollama_model()}+openai:{s.OPENAI_MODEL}"
            if ollama_ok
            else f"openai:{s.OPENAI_MODEL}"
        )
        return AgentResponse(
            narrative=narrative,
            sentiment=_extract_sentiment(narrative),
            evidence=evidence,
            confidence=0.85,
            model_used=model_used,
            complexity=complexity,
        )

    if ollama_ok:
        # Only Ollama available for high complexity
        model = _pick_ollama_model()
        prompt = (
            f"Question: {query}\n\n"
            f"Context:\n{context}\n\n"
            f"Provide a detailed investment analysis. SENTIMENT: bullish|bearish|neutral"
        )
        narrative = await _call_ollama(prompt, model)
        return AgentResponse(
            narrative=narrative,
            sentiment=_extract_sentiment(narrative),
            evidence=evidence,
            confidence=0.65,
            model_used=f"ollama:{model}",
            complexity=complexity,
        )

    return _no_backend_response(query, complexity, evidence)


def _extract_sentiment(text: str) -> str:
    text_lower = text.lower()
    for line in reversed(text_lower.split("\n")):
        if "sentiment:" in line:
            if "bullish" in line:
                return "bullish"
            if "bearish" in line:
                return "bearish"
            if "neutral" in line:
                return "neutral"
    # Fallback: count keywords
    b = text_lower.count("bullish") + text_lower.count("positive") + text_lower.count("upside")
    be = text_lower.count("bearish") + text_lower.count("negative") + text_lower.count("downside")
    if b > be:
        return "bullish"
    if be > b:
        return "bearish"
    return "neutral"


def _no_backend_response(query: str, complexity: Complexity, evidence: list) -> AgentResponse:
    return AgentResponse(
        narrative=(
            "No LLM backend is available. "
            "Start Ollama or set OPENAI_API_KEY in .env to get AI-generated answers."
        ),
        sentiment="neutral",
        evidence=evidence,
        confidence=0.0,
        model_used="none",
        complexity=complexity,
    )
