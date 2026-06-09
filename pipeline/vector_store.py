"""ChromaDB vector store with time-weighted retrieval and TTL enforcement."""
from __future__ import annotations

import logging
import math
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


def _get_settings():
    from config.settings import settings
    return settings


@dataclass
class SearchResult:
    doc_id: str
    text: str
    source: str
    ticker: str | None
    category: str
    timestamp: datetime
    semantic_score: float
    time_weighted_score: float
    metadata: dict


def time_weighted_score(
    semantic_score: float,
    published_at: datetime,
    lambda_val: float = 0.1,
) -> float:
    """Score = semantic_score × exp(−λ × days_since_publish)."""
    if published_at.tzinfo is None:
        published_at = published_at.replace(tzinfo=timezone.utc)
    now = datetime.now(tz=timezone.utc)
    days_old = max(0, (now - published_at).total_seconds() / 86400)
    decay = math.exp(-lambda_val * days_old)
    return semantic_score * decay


class VectorStore:
    """ChromaDB wrapper with time-weighted retrieval."""

    def __init__(self) -> None:
        self._client: Any = None
        self._collection: Any = None
        self._initialized = False

    def initialize(self) -> None:
        import chromadb

        s = _get_settings()
        self._client = chromadb.PersistentClient(path=s.CHROMA_PATH)
        self._collection = self._client.get_or_create_collection(
            name=s.CHROMA_COLLECTION,
            metadata={"hnsw:space": "cosine"},
        )
        self._initialized = True
        logger.info(
            "ChromaDB initialized at %s (collection=%s, docs=%d)",
            s.CHROMA_PATH,
            s.CHROMA_COLLECTION,
            self._collection.count(),
        )

    def _ensure_init(self) -> None:
        if not self._initialized:
            self.initialize()

    # ── add ───────────────────────────────────────────────────────────────────

    def add_document(self, doc: dict, embedding: list[float]) -> str:
        """Upsert a document with its pre-computed embedding.

        doc must have: id, text, source, ticker, category, timestamp, metadata
        Returns the stored document ID.
        """
        self._ensure_init()

        doc_id = doc.get("id") or str(uuid.uuid4())
        timestamp = doc.get("timestamp", datetime.utcnow().isoformat())

        meta = {
            "source": doc.get("source", ""),
            "ticker": doc.get("ticker") or "",
            "category": doc.get("category", "triagem"),
            "timestamp": timestamp,
        }
        # Merge any extra metadata (flatten to str values for Chroma)
        for k, v in (doc.get("metadata") or {}).items():
            meta[str(k)] = str(v)

        self._collection.upsert(
            ids=[doc_id],
            embeddings=[embedding],
            documents=[doc.get("text", "")],
            metadatas=[meta],
        )
        logger.debug("Upserted doc id=%s source=%s", doc_id, meta["source"])
        return doc_id

    # ── search ────────────────────────────────────────────────────────────────

    def search(
        self,
        query_embedding: list[float],
        k: int = 10,
        decay_lambda: float | None = None,
        ticker_filter: str | None = None,
        disable_decay: bool = False,
    ) -> list[SearchResult]:
        """Semantic search with optional time-weighted re-ranking.

        Args:
            query_embedding: Pre-computed query vector.
            k: Number of results to return.
            decay_lambda: Override λ for this query (uses category default if None).
            ticker_filter: Restrict to a specific ticker.
            disable_decay: If True, return pure semantic ranking (historical queries).
        """
        self._ensure_init()
        s = _get_settings()

        where: dict | None = None
        if ticker_filter:
            where = {"ticker": ticker_filter}

        # Fetch more candidates so re-ranking keeps k results
        n_candidates = min(k * 3, max(k, 30))

        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=n_candidates,
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        ttl_days = s.CHROMA_TTL_DAYS
        now = datetime.now(tz=timezone.utc)

        scored: list[SearchResult] = []
        for text, meta, distance in zip(docs, metas, distances):
            # Cosine distance → similarity
            semantic = max(0.0, 1.0 - distance)

            ts_str = meta.get("timestamp", "")
            try:
                ts = datetime.fromisoformat(ts_str)
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
            except Exception:
                ts = now

            # TTL filter
            age_days = (now - ts).total_seconds() / 86400
            if age_days > ttl_days:
                logger.debug("Skipping doc older than TTL (%d days)", ttl_days)
                continue

            if disable_decay:
                tw_score = semantic
                lam = 0.0
            else:
                category = meta.get("category", "triagem")
                lam = decay_lambda if decay_lambda is not None else s.DECAY_LAMBDAS.get(category, 0.1)
                tw_score = time_weighted_score(semantic, ts, lam)

            scored.append(
                SearchResult(
                    doc_id=meta.get("id", ""),
                    text=text,
                    source=meta.get("source", ""),
                    ticker=meta.get("ticker") or None,
                    category=meta.get("category", "triagem"),
                    timestamp=ts,
                    semantic_score=semantic,
                    time_weighted_score=tw_score,
                    metadata=dict(meta),
                )
            )

        scored.sort(key=lambda r: r.time_weighted_score, reverse=True)
        return scored[:k]

    # ── vacuum ────────────────────────────────────────────────────────────────

    def get_expired_docs(self) -> list[dict]:
        """Return all documents older than CHROMA_TTL_DAYS."""
        self._ensure_init()
        s = _get_settings()

        all_docs = self._collection.get(include=["documents", "metadatas"])
        ids = all_docs.get("ids", [])
        docs = all_docs.get("documents", [])
        metas = all_docs.get("metadatas", [])

        now = datetime.now(tz=timezone.utc)
        expired = []
        for doc_id, text, meta in zip(ids, docs, metas):
            ts_str = meta.get("timestamp", "")
            try:
                ts = datetime.fromisoformat(ts_str)
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
                age_days = (now - ts).total_seconds() / 86400
                if age_days > s.CHROMA_TTL_DAYS:
                    expired.append({"id": doc_id, "text": text, "metadata": meta})
            except Exception:
                continue

        return expired

    def delete_documents(self, doc_ids: list[str]) -> None:
        """Delete a batch of documents by ID."""
        self._ensure_init()
        if doc_ids:
            self._collection.delete(ids=doc_ids)
            logger.info("Deleted %d expired documents from ChromaDB", len(doc_ids))

    def count(self) -> int:
        self._ensure_init()
        return self._collection.count()


# Module-level singleton
_store: VectorStore | None = None


def get_vector_store() -> VectorStore:
    global _store
    if _store is None:
        _store = VectorStore()
        _store.initialize()
    return _store
