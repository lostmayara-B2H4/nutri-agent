"""LlamaIndex-based embedder.

Primary: nomic-embed-text via Ollama (local, free).
Fallback: text-embedding-3-small via OpenAI (when Ollama unavailable).
"""
from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# Document schema
# {
#   id: str,
#   text: str,
#   source: str,
#   ticker: str | None,
#   category: str,
#   timestamp: str (ISO-8601),
#   metadata: dict
# }


def _get_settings():
    from config.settings import settings
    return settings


async def check_ollama_available() -> bool:
    """Return True if the configured Ollama model is available."""
    s = _get_settings()
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{s.OLLAMA_BASE_URL}/api/tags")
            data = resp.json()
            model_names = " ".join(m["name"] for m in data.get("models", []))
            primary = s.OLLAMA_MODEL.split(":")[0]
            return primary in model_names
    except Exception:
        return False


async def check_ollama_fallback_available() -> bool:
    """Return True if the fallback Ollama model (small) is available."""
    s = _get_settings()
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{s.OLLAMA_BASE_URL}/api/tags")
            data = resp.json()
            model_names = " ".join(m["name"] for m in data.get("models", []))
            fallback = s.OLLAMA_FALLBACK_MODEL.split(":")[0]
            return fallback in model_names
    except Exception:
        return False


class DocumentEmbedder:
    """Embeds documents using Ollama nomic-embed-text or OpenAI as fallback."""

    def __init__(self) -> None:
        self._embed_model: Any = None
        self._backend: str = "uninitialized"

    async def initialize(self) -> None:
        """Detect available backend and initialize the embedding model."""
        s = _get_settings()

        if await check_ollama_available():
            self._embed_model = await self._build_ollama_embedder(s.OLLAMA_MODEL)
            self._backend = f"ollama:{s.OLLAMA_MODEL}"
            logger.info("Embedder: using Ollama %s", s.OLLAMA_MODEL)
            return

        # Try Ollama fallback model
        if await check_ollama_fallback_available():
            self._embed_model = await self._build_ollama_embedder(s.OLLAMA_FALLBACK_MODEL)
            self._backend = f"ollama:{s.OLLAMA_FALLBACK_MODEL}"
            logger.warning(
                "Embedder: primary Ollama model unavailable, using fallback %s",
                s.OLLAMA_FALLBACK_MODEL,
            )
            return

        # Fall back to Ollama nomic-embed-text if at all available
        try:
            self._embed_model = await self._build_ollama_embedder("nomic-embed-text")
            self._backend = "ollama:nomic-embed-text"
            logger.warning("Embedder: using Ollama nomic-embed-text")
            return
        except Exception:
            pass

        # Final fallback: OpenAI
        if s.OPENAI_API_KEY:
            self._embed_model = self._build_openai_embedder(s)
            self._backend = "openai:text-embedding-3-small"
            logger.warning(
                "Embedder: Ollama unavailable, falling back to OpenAI text-embedding-3-small"
            )
            return

        raise RuntimeError(
            "No embedding backend available. "
            "Start Ollama or set OPENAI_API_KEY in .env"
        )

    @property
    def backend(self) -> str:
        return self._backend

    async def _build_ollama_embedder(self, model_name: str) -> Any:
        """Build LlamaIndex OllamaEmbedding."""
        from llama_index.embeddings.ollama import OllamaEmbedding
        s = _get_settings()
        embedder = OllamaEmbedding(
            model_name=model_name,
            base_url=s.OLLAMA_BASE_URL,
        )
        # Smoke-test
        _ = embedder.get_text_embedding("test")
        return embedder

    def _build_openai_embedder(self, s: Any) -> Any:
        """Build LlamaIndex OpenAIEmbedding."""
        from llama_index.embeddings.openai import OpenAIEmbedding
        return OpenAIEmbedding(
            model="text-embedding-3-small",
            api_key=s.OPENAI_API_KEY,
        )

    def embed_text(self, text: str) -> list[float]:
        """Synchronous embedding for a raw text string."""
        if self._embed_model is None:
            raise RuntimeError("Call embedder.initialize() before embed_text()")
        return self._embed_model.get_text_embedding(text)

    def embed_document(self, doc: dict) -> list[float]:
        """Embed a document dict.

        Expected keys: id, text, source, ticker, category, timestamp, metadata.
        Returns embedding vector as list[float].
        """
        if self._embed_model is None:
            raise RuntimeError("Call embedder.initialize() before embed_document()")
        text = doc.get("text", "")
        return self._embed_model.get_text_embedding(text)

    def embed_query(self, query: str) -> list[float]:
        """Embed a query string for retrieval."""
        if self._embed_model is None:
            raise RuntimeError("Call embedder.initialize() before embed_query()")
        return self._embed_model.get_query_embedding(query)


# Module-level singleton
_embedder: DocumentEmbedder | None = None


async def get_embedder() -> DocumentEmbedder:
    """Return (and lazily initialize) the module-level embedder singleton."""
    global _embedder
    if _embedder is None:
        _embedder = DocumentEmbedder()
        await _embedder.initialize()
    return _embedder
