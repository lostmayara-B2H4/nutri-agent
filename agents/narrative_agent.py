"""Narrative agent — retrieves relevant docs and generates investment narrative."""
from __future__ import annotations

import logging
from dataclasses import asdict, dataclass

from agents.router import AgentResponse, route_query

logger = logging.getLogger(__name__)


def _get_settings():
    from config.settings import settings
    return settings


@dataclass
class NarrativeResult:
    question: str
    narrative: str
    sentiment: str
    evidence: list[str]
    confidence: float
    model_used: str
    sources: list[dict]


async def answer_question(
    question: str,
    ticker: str | None = None,
    use_history: bool = False,
    k: int = 10,
) -> NarrativeResult:
    """Full RAG pipeline: embed query → search → route → generate narrative.

    Args:
        question: User's natural language question.
        ticker: Optional ticker filter for retrieval.
        use_history: If True, disable time-decay for historical queries.
        k: Number of docs to retrieve.
    """
    from pipeline.embedder import get_embedder
    from pipeline.vector_store import get_vector_store

    s = _get_settings()

    # 1. Embed the query
    embedder = await get_embedder()
    query_embedding = embedder.embed_query(question)

    # 2. Retrieve relevant documents
    store = get_vector_store()

    # Determine decay lambda from ticker or use default
    decay_lambda: float | None = None
    if ticker:
        # Find the category for this ticker
        tickers = s.TICKERS
        if len(tickers) > 0 and ticker == tickers[0]:
            decay_lambda = s.DECAY_LAMBDAS.get("piloto_ativo1", 0.08)
        elif len(tickers) > 1 and ticker == tickers[1]:
            decay_lambda = s.DECAY_LAMBDAS.get("piloto_ativo2", 0.08)

    docs = store.search(
        query_embedding=query_embedding,
        k=k,
        decay_lambda=decay_lambda,
        ticker_filter=ticker,
        disable_decay=use_history,
    )

    logger.info(
        "NarrativeAgent: retrieved %d docs for '%s' (ticker=%s, history=%s)",
        len(docs),
        question[:60],
        ticker,
        use_history,
    )

    # 3. Route query to appropriate LLM pipeline
    response: AgentResponse = await route_query(question, docs)

    # 4. Build sources list
    sources = [
        {
            "source": doc.source,
            "ticker": doc.ticker,
            "category": doc.category,
            "timestamp": doc.timestamp.isoformat(),
            "score": round(doc.time_weighted_score, 4),
            "snippet": doc.text[:150],
        }
        for doc in docs[:5]
    ]

    return NarrativeResult(
        question=question,
        narrative=response.narrative,
        sentiment=response.sentiment,
        evidence=response.evidence,
        confidence=response.confidence,
        model_used=response.model_used,
        sources=sources,
    )
