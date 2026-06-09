"""ChromaDB Vacuum Job — archive expired docs to data lake, then delete from Chroma.

Runs weekly via APScheduler (see scheduler/jobs.py).
Documents older than CHROMA_TTL_DAYS are:
  1. Exported to the data lake (if not already stored)
  2. Deleted from ChromaDB
"""
from __future__ import annotations

import logging
from datetime import datetime

logger = logging.getLogger(__name__)


async def run_vacuum() -> dict:
    """Execute the vacuum job. Returns a summary dict."""
    from pipeline.data_lake import get_data_lake
    from pipeline.vector_store import get_vector_store

    store = get_vector_store()
    lake = get_data_lake()

    logger.info("ChromaDB vacuum starting — scanning for expired docs")

    expired = store.get_expired_docs()

    if not expired:
        logger.info("Vacuum: no expired documents found")
        return {"archived": 0, "deleted": 0, "timestamp": datetime.utcnow().isoformat()}

    archived = 0
    to_delete: list[str] = []

    for item in expired:
        doc_id = item["id"]
        meta = item.get("metadata", {})

        # Build object key
        category = meta.get("category", "triagem")
        ts_str = meta.get("timestamp", datetime.utcnow().isoformat())
        try:
            date_str = ts_str[:10]
        except Exception:
            date_str = datetime.utcnow().strftime("%Y-%m-%d")

        object_key = f"{category}/{date_str}/{doc_id}.json"

        # Archive to data lake if not already there
        if not lake.exists(object_key):
            doc = {
                "id": doc_id,
                "text": item["text"],
                "category": category,
                "timestamp": ts_str,
                "metadata": meta,
                "archived_at": datetime.utcnow().isoformat(),
                "source": "chroma_vacuum",
            }
            lake.store(doc)
            archived += 1

        to_delete.append(doc_id)

    # Bulk delete from ChromaDB
    store.delete_documents(to_delete)

    summary = {
        "archived": archived,
        "deleted": len(to_delete),
        "timestamp": datetime.utcnow().isoformat(),
    }
    logger.info("Vacuum complete: %s", summary)
    return summary
