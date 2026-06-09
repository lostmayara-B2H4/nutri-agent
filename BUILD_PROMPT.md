# NutriAgent — Build Task

You are building **NutriAgent**, a generic investment research AI co-pilot that runs 24/7 on a Mac Mini M4 Pro (32GB RAM). The system ingests data, categorizes it, builds a RAG knowledge base, and answers investor questions via Telegram.

## ⚠️ Critical Design Principle
This is a **generic, replicable product** — not just for one client. Email is email. Tickers are config. Every client-specific detail lives in `.env` or `config/settings.py`. Zero hardcoding.

## Full Spec
Read `SPEC_v3.md` for complete requirements. `PLANO_FASE1.md` has the Phase 1 plan.

## Architecture Overview

```
nutri-agent/
├── config/
│   └── settings.py          # Pydantic Settings — ALL config from .env
├── connectors/              # EMAIL CONNECTOR BOX (pluggable)
│   ├── base.py              # Abstract EmailConnector
│   ├── imap.py              # Generic IMAP (any email provider)
│   ├── gmail.py             # Gmail OAuth via google-auth
│   └── outlook.py           # Microsoft Graph API (MSAL) — stub OK
├── pipeline/
│   ├── embedder.py          # LlamaIndex + nomic-embed-text (Ollama)
│   ├── data_lake.py         # MinIO S3 client (or local fs fallback)
│   ├── vector_store.py      # ChromaDB client with TTL + time-weighted retrieval
│   └── vacuum_job.py        # ChromaDB vacuum (>90 days → MinIO archive)
├── collectors/
│   ├── base.py              # AbstractCollector with 3-level fallback pattern
│   ├── news_collector.py    # Yahoo Finance via yfinance + BS4
│   └── email_collector.py   # Uses connector from connectors/
├── agents/
│   ├── narrative_agent.py   # CrewAI — Router Pattern: Ollama sumarize → OpenAI synthesize
│   ├── sentiment_agent.py   # CrewAI — Ollama local classify bullish/bearish/neutral
│   └── router.py            # Complexity-based routing (local vs cloud)
├── api/
│   └── main.py              # FastAPI — /search /health /query endpoints
├── bot/
│   └── telegram_bot.py      # python-telegram-bot — conversational interface
├── scheduler/
│   └── jobs.py              # APScheduler (no Prefect for MVP) — cron jobs
├── tests/
│   └── test_pipeline.py     # Basic smoke tests
├── docker-compose.yml       # ChromaDB + MinIO
├── .env.example             # All required env vars documented
├── requirements.txt
├── install.sh               # One-command setup
└── README.md
```

## What to Build (Phase 1 + Foundation)

### Priority 1 — Must work today:

**1. `config/settings.py`**
```python
# Pydantic Settings v2
class Settings(BaseSettings):
    # Email connector
    EMAIL_CONNECTOR: str = "imap"  # imap | gmail | outlook
    IMAP_HOST: str = "imap.gmail.com"
    IMAP_PORT: int = 993
    IMAP_USERNAME: str = ""
    IMAP_PASSWORD: str = ""  # Gmail: app password
    IMAP_FOLDER: str = "INBOX"
    
    # Tickers to track
    TICKERS: list[str] = ["UMG.AS", "RSP"]
    
    # LLM
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OLLAMA_MODEL: str = "qwen2.5:32b"  # fallback: llama3.2:3b
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    
    # Vector DB
    CHROMA_PATH: str = "./data/chroma"
    CHROMA_TTL_DAYS: int = 90
    
    # Data Lake
    DATA_LAKE_PATH: str = "./data/lake"  # local fs for MVP
    
    # Telegram
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_ALLOWED_USERS: list[int] = []
    
    # Categories (7 fixed)
    EMAIL_CATEGORIES: list[str] = [
        "macro_juros", "equity_research", "piloto_ativo1", 
        "piloto_ativo2", "alertas_criticos", "calendario", "triagem"
    ]
    
    # Decay lambdas per category
    DECAY_LAMBDAS: dict = {
        "macro_juros": 0.1,
        "equity_research": 0.05,
        "piloto_ativo1": 0.08,
        "piloto_ativo2": 0.08,
        "alertas_criticos": 0.3,
        "calendario": 0.2,
        "triagem": 0.15,
    }
```

**2. `connectors/imap.py`** — Full working IMAP connector
- Connect with SSL, list folders, fetch unread emails
- Returns list of `EmailMessage` dataclass: id, subject, body (300 chars), sender, date, folder
- Mark as read after fetch
- Error handling with retries

**3. `connectors/base.py`** — Abstract EmailConnector
- `EmailMessage` dataclass
- `AbstractEmailConnector` with methods: connect(), fetch_unread(folder, limit) → list[EmailMessage], mark_read(id)
- Factory function: `get_connector(settings) → AbstractEmailConnector`

**4. `pipeline/embedder.py`** — LlamaIndex embeddings
- Use `nomic-embed-text` via Ollama (fallback to `text-embedding-3-small` OpenAI if Ollama unavailable)
- `embed_document(doc: dict) → list[float]`
- Document schema: {id, text, source, ticker, category, timestamp, metadata}

**5. `pipeline/vector_store.py`** — ChromaDB with time-weighted retrieval
- Initialize ChromaDB at `CHROMA_PATH`
- `add_document(doc, embedding)`
- `search(query, k=10, decay_lambda=0.1, ticker_filter=None) → list[SearchResult]`
- Time-weighted score: `score = semantic_score * exp(-λ * days_since_publish)`
- TTL check on query: skip docs older than `CHROMA_TTL_DAYS`

**6. `agents/router.py`** — Complexity router
- Classify query: low/medium/high/critical
- Low/Medium → Ollama only
- High/Critical → Ollama sumarize + OpenAI synthesize
- `route_query(query: str, docs: list) → AgentResponse`

**7. `agents/narrative_agent.py`** — Main reasoning agent
- Uses router to decide local vs cloud
- Returns structured response: {narrative, sentiment, evidence, confidence}

**8. `api/main.py`** — FastAPI
- `GET /health` → status
- `POST /query` body: {question, ticker?, use_history?} → {answer, sources, model_used}
- `POST /ingest/email` → trigger email ingestion cycle
- Auth: X-API-Key header

**9. `bot/telegram_bot.py`** — Telegram bot
- Commands: `/start`, `/query <question>`, `/status`, `/ingest`
- Allowed users from `TELEGRAM_ALLOWED_USERS`
- Pretty-print responses with markdown

**10. `scheduler/jobs.py`** — APScheduler
- Email ingestion: every 5 min
- News collection: every 15 min
- Vacuum job: weekly

**11. `collectors/news_collector.py`** — Yahoo Finance
- Use `yfinance` to fetch news for each ticker
- Fallback to Alpha Vantage if available

**12. `docker-compose.yml`**
```yaml
services:
  chromadb:
    image: chromadb/chroma:latest
    ports: ["8001:8000"]
    volumes: ["./data/chroma:/chroma/chroma"]
  minio:
    image: minio/minio:latest
    ports: ["9000:9000", "9001:9001"]
    environment:
      MINIO_ROOT_USER: nutri
      MINIO_ROOT_PASSWORD: nutriagent2026
    command: server /data --console-address ":9001"
    volumes: ["./data/minio:/data"]
```

**13. `.env.example`** — Complete with all vars documented

**14. `install.sh`** — One command:
```bash
#!/bin/bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
echo "✅ NutriAgent installed. Edit .env then run: python -m bot.telegram_bot"
```

**15. `README.md`** — Setup in 5 steps

## Email Classification Logic

In `collectors/email_collector.py`:
```python
async def classify_email(email: EmailMessage, settings: Settings) -> str:
    """Use GPT-4o-mini to classify email into one of 7 categories."""
    prompt = f"""Classify this email into exactly one category.
Categories: {', '.join(settings.EMAIL_CATEGORIES)}
Subject: {email.subject}
Body: {email.body[:300]}
Reply with ONLY the category name."""
    # Call OpenAI gpt-4o-mini
    # Return category string
```

## Time-Weighted Retrieval Formula

```python
import math
from datetime import datetime

def time_weighted_score(semantic_score: float, published_at: datetime, lambda_val: float = 0.1) -> float:
    days_old = (datetime.utcnow() - published_at).days
    decay = math.exp(-lambda_val * days_old)
    return semantic_score * decay
```

## Requirements

```
# requirements.txt
fastapi>=0.115.0
uvicorn[standard]>=0.34.0
pydantic-settings>=2.0.0
chromadb>=0.6.0
llama-index-core>=0.12.0
llama-index-embeddings-ollama>=0.5.0
llama-index-embeddings-openai>=0.3.0
llama-index-vector-stores-chroma>=0.4.0
openai>=1.68.0
python-telegram-bot>=21.0
apscheduler>=3.10.0
yfinance>=0.2.50
beautifulsoup4>=4.12.0
requests>=2.32.0
python-dotenv>=1.0.0
minio>=7.2.0
imapclient>=3.0.1
email-validator>=2.2.0
httpx>=0.27.0
```

## Ollama Fallback Logic

In `agents/router.py` and `pipeline/embedder.py`:
```python
async def check_ollama_available() -> bool:
    try:
        r = httpx.get(f"{settings.OLLAMA_BASE_URL}/api/tags", timeout=2)
        models = [m['name'] for m in r.json().get('models', [])]
        return settings.OLLAMA_MODEL.split(':')[0] in ' '.join(models)
    except:
        return False

# If qwen2.5:32b not ready, fall back to llama3.2:3b
# If neither, use OpenAI only
```

## Git Workflow
- Commit after each major component: `feat: add IMAP connector`, `feat: add ChromaDB time-weighted search`, etc.
- Push to `main` after each commit
- Write commit messages in English

## When done, run:
```
openclaw system event --text "NutriAgent build complete — repo borismolt/nutri-agent ready" --mode now
```
