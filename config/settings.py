from __future__ import annotations

import json
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ── Email connector ───────────────────────────────────────────────────────
    EMAIL_CONNECTOR: str = "imap"          # imap | gmail | outlook
    IMAP_HOST: str = "imap.gmail.com"
    IMAP_PORT: int = 993
    IMAP_USERNAME: str = ""
    IMAP_PASSWORD: str = ""               # Gmail: use an App Password
    IMAP_FOLDER: str = "INBOX"

    # ── Tickers to track ─────────────────────────────────────────────────────
    TICKERS: list[str] = ["UMG.AS", "RSP"]

    # ── LLM ──────────────────────────────────────────────────────────────────
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OLLAMA_MODEL: str = "qwen2.5:32b"     # fallback: llama3.2:3b
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_FALLBACK_MODEL: str = "llama3.2:3b"

    # ── Vector DB ─────────────────────────────────────────────────────────────
    CHROMA_PATH: str = "./data/chroma"
    CHROMA_TTL_DAYS: int = 90
    CHROMA_COLLECTION: str = "nutri_agent"

    # ── Data Lake ─────────────────────────────────────────────────────────────
    DATA_LAKE_PATH: str = "./data/lake"    # local fs for MVP

    # MinIO (optional — used when MINIO_ENABLED=true)
    MINIO_ENABLED: bool = False
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "nutri"
    MINIO_SECRET_KEY: str = "nutriagent2026"
    MINIO_BUCKET: str = "nutri-lake"
    MINIO_SECURE: bool = False

    # ── Telegram ──────────────────────────────────────────────────────────────
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_ALLOWED_USERS: list[int] = []

    # ── FastAPI ───────────────────────────────────────────────────────────────
    API_KEY: str = "change-me-in-dotenv"
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000

    # ── CORS ──────────────────────────────────────────────────────────────────
    CORS_ORIGINS: list[str] = ["http://localhost:5173"]

    # ── Email categories (7 fixed) ────────────────────────────────────────────
    EMAIL_CATEGORIES: list[str] = [
        "macro_juros",
        "equity_research",
        "piloto_ativo1",
        "piloto_ativo2",
        "alertas_criticos",
        "calendario",
        "triagem",
    ]

    # ── Decay lambdas per category ────────────────────────────────────────────
    DECAY_LAMBDAS: dict[str, float] = {
        "macro_juros": 0.1,
        "equity_research": 0.05,
        "piloto_ativo1": 0.08,
        "piloto_ativo2": 0.08,
        "alertas_criticos": 0.3,
        "calendario": 0.2,
        "triagem": 0.15,
    }

    # ── Scheduler intervals (seconds) ─────────────────────────────────────────
    EMAIL_POLL_INTERVAL_SECONDS: int = 300     # 5 min
    NEWS_POLL_INTERVAL_SECONDS: int = 900      # 15 min
    VACUUM_INTERVAL_HOURS: int = 168           # 7 days

    # ── Microsoft Graph API (Outlook connector) ───────────────────────────────
    MS_GRAPH_TENANT_ID: str = ""
    MS_GRAPH_CLIENT_ID: str = ""
    MS_GRAPH_CLIENT_SECRET: str = ""

    # ── Gmail OAuth ────────────────────────────────────────────────────────────
    GMAIL_CREDENTIALS_FILE: str = "credentials.json"
    GMAIL_TOKEN_FILE: str = "token.json"

    # ── Alpha Vantage (news fallback) ─────────────────────────────────────────
    ALPHA_VANTAGE_API_KEY: str = ""

    # ── Database ──────────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql://nutri:nutri@localhost/nutri_agent"

    # ── Auth / JWT ────────────────────────────────────────────────────────────
    JWT_SECRET_KEY: str = "change-this-to-random-32-bytes-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    @field_validator("TICKERS", "TELEGRAM_ALLOWED_USERS", "EMAIL_CATEGORIES", "CORS_ORIGINS", mode="before")
    @classmethod
    def parse_list(cls, v: Any) -> Any:
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return [item.strip() for item in v.split(",") if item.strip()]
        return v

    @field_validator("DECAY_LAMBDAS", mode="before")
    @classmethod
    def parse_dict(cls, v: Any) -> Any:
        if isinstance(v, str):
            return json.loads(v)
        return v


# Singleton — import `settings` everywhere
settings = Settings()
