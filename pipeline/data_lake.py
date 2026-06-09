"""Data lake abstraction — local filesystem (MVP) or MinIO (S3-compatible).

Documents are stored as JSON files keyed by:
  {category}/{YYYY-MM-DD}/{doc_id}.json

When MINIO_ENABLED=true, files are pushed to MinIO bucket instead.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


def _get_settings():
    from config.settings import settings
    return settings


class DataLake:
    """Unified data lake client.

    Auto-detects whether to use local filesystem or MinIO based on settings.
    """

    def __init__(self) -> None:
        self._minio: object | None = None
        self._initialized = False

    def initialize(self) -> None:
        s = _get_settings()
        if s.MINIO_ENABLED:
            self._init_minio(s)
        else:
            Path(s.DATA_LAKE_PATH).mkdir(parents=True, exist_ok=True)
            logger.info("DataLake: using local fs at %s", s.DATA_LAKE_PATH)
        self._initialized = True

    def _init_minio(self, s) -> None:
        try:
            from minio import Minio
        except ImportError as exc:
            raise ImportError(
                "MinIO backend requires: pip install minio"
            ) from exc

        self._minio = Minio(
            s.MINIO_ENDPOINT,
            access_key=s.MINIO_ACCESS_KEY,
            secret_key=s.MINIO_SECRET_KEY,
            secure=s.MINIO_SECURE,
        )
        # Create bucket if it doesn't exist
        if not self._minio.bucket_exists(s.MINIO_BUCKET):  # type: ignore[attr-defined]
            self._minio.make_bucket(s.MINIO_BUCKET)  # type: ignore[attr-defined]
            logger.info("MinIO: created bucket %s", s.MINIO_BUCKET)
        else:
            logger.info("MinIO: connected to bucket %s", s.MINIO_BUCKET)

    # ── public API ────────────────────────────────────────────────────────────

    def store(self, doc: dict) -> str:
        """Persist a document. Returns the object key/path."""
        if not self._initialized:
            self.initialize()

        doc_id = doc.get("id", "")
        category = doc.get("category", "triagem")
        timestamp = doc.get("timestamp", datetime.utcnow().isoformat())

        try:
            date_str = timestamp[:10]  # YYYY-MM-DD
        except Exception:
            date_str = datetime.utcnow().strftime("%Y-%m-%d")

        object_key = f"{category}/{date_str}/{doc_id}.json"
        data = json.dumps(doc, ensure_ascii=False, default=str)

        s = _get_settings()
        if s.MINIO_ENABLED and self._minio is not None:
            self._store_minio(object_key, data.encode("utf-8"), s.MINIO_BUCKET)
        else:
            self._store_local(object_key, data, s.DATA_LAKE_PATH)

        logger.debug("Stored doc %s → %s", doc_id, object_key)
        return object_key

    def load(self, object_key: str) -> dict | None:
        """Load a document by its object key. Returns None if not found."""
        if not self._initialized:
            self.initialize()
        s = _get_settings()
        if s.MINIO_ENABLED and self._minio is not None:
            return self._load_minio(object_key, s.MINIO_BUCKET)
        else:
            return self._load_local(object_key, s.DATA_LAKE_PATH)

    def exists(self, object_key: str) -> bool:
        if not self._initialized:
            self.initialize()
        s = _get_settings()
        if s.MINIO_ENABLED and self._minio is not None:
            try:
                self._minio.stat_object(s.MINIO_BUCKET, object_key)  # type: ignore[attr-defined]
                return True
            except Exception:
                return False
        else:
            return Path(s.DATA_LAKE_PATH, object_key).exists()

    # ── local fs helpers ──────────────────────────────────────────────────────

    def _store_local(self, key: str, data: str, base_path: str) -> None:
        path = Path(base_path) / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data, encoding="utf-8")

    def _load_local(self, key: str, base_path: str) -> dict | None:
        path = Path(base_path) / key
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    # ── MinIO helpers ─────────────────────────────────────────────────────────

    def _store_minio(self, key: str, data: bytes, bucket: str) -> None:
        import io
        self._minio.put_object(  # type: ignore[attr-defined]
            bucket, key, io.BytesIO(data), length=len(data), content_type="application/json"
        )

    def _load_minio(self, key: str, bucket: str) -> dict | None:
        try:
            resp = self._minio.get_object(bucket, key)  # type: ignore[attr-defined]
            return json.loads(resp.read())
        except Exception:
            return None


# Singleton
_lake: DataLake | None = None


def get_data_lake() -> DataLake:
    global _lake
    if _lake is None:
        _lake = DataLake()
        _lake.initialize()
    return _lake
