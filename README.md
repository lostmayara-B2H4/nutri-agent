# NutriAgent

An AI-powered investment research co-pilot that ingests emails and financial news, stores them in a vector database, and answers questions using local LLMs (Ollama) with OpenAI as fallback.

## What is NutriAgent?

NutriAgent continuously monitors your investment-related email inbox and financial news feeds, classifies and embeds documents with time-weighted scoring, then lets you query your entire research corpus via a Telegram bot or REST API. It prioritises recent information using exponential decay while keeping historical data searchable.

**Key features:**
- Email ingestion via IMAP, Gmail OAuth, or Microsoft Graph (Outlook)
- News collection from Yahoo Finance / Alpha Vantage
- ChromaDB vector store with time-weighted re-ranking
- Local-first LLM via Ollama (`qwen2.5:32b`), falls back to OpenAI `gpt-4o-mini`
- Telegram bot for on-the-go queries
- FastAPI REST interface with API-key auth
- APScheduler for automated polling and weekly vacuum

---

## Quick Start

**Prerequisites:** Python 3.11+, [Ollama](https://ollama.com) (optional but recommended), Docker (for ChromaDB/MinIO services).

### 1. Clone and install

```bash
git clone https://github.com/borismolt/nutri-agent.git
cd nutri-agent
bash install.sh
```

### 2. Configure

```bash
# The installer already copied .env.example → .env
nano .env   # set at minimum: OPENAI_API_KEY, IMAP_* or TELEGRAM_BOT_TOKEN
```

### 3. Start infrastructure (optional)

```bash
docker compose up -d   # starts ChromaDB on :8001, MinIO on :9000
```

### 4. Pull an LLM (optional, free)

```bash
ollama pull llama3.2:3b        # fast, ~2 GB
ollama pull qwen2.5:32b        # best quality, ~20 GB
```

### 5. Run NutriAgent

```bash
source venv/bin/activate
python __main__.py
# API: http://localhost:8000/docs
# Bot: message your Telegram bot
```

---

## Email Connector

NutriAgent supports three email backends. Switch by setting `EMAIL_CONNECTOR` in `.env`:

| Value | Description | Required credentials |
|-------|-------------|----------------------|
| `imap` | Generic SSL IMAP — works with Gmail, Outlook.com, Fastmail, etc. | `IMAP_HOST`, `IMAP_USERNAME`, `IMAP_PASSWORD` |
| `gmail` | Gmail OAuth2 — no App Password needed | `GMAIL_CREDENTIALS_FILE`, `GMAIL_TOKEN_FILE` |
| `outlook` | Microsoft Graph API — corporate O365 | `MS_GRAPH_TENANT_ID`, `MS_GRAPH_CLIENT_ID`, `MS_GRAPH_CLIENT_SECRET` |

**Gmail App Password (recommended for IMAP):**
1. Enable 2FA on your Google account
2. Go to [Google App Passwords](https://myaccount.google.com/apppasswords)
3. Create a password → paste it as `IMAP_PASSWORD`

**Gmail OAuth:**
1. Create a project in [Google Cloud Console](https://console.cloud.google.com)
2. Enable Gmail API, download `credentials.json`
3. Run the bot once — it will open a browser for consent and cache `token.json`

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                    Telegram Bot                      │
│              /query /status /ingest                  │
└────────────────────┬────────────────────────────────┘
                     │ direct call
┌────────────────────▼────────────────────────────────┐
│               FastAPI REST API                       │
│         POST /query  POST /ingest/*                  │
└──────┬─────────────┬──────────────┬─────────────────┘
       │             │              │
  Narrative      Email          News
  Agent          Collector      Collector
  (GPT/Ollama)   (IMAP/Gmail/   (yfinance/
                  Outlook)       AlphaVantage)
       │             │              │
       └─────────────▼──────────────┘
              Pipeline
        ┌─────────────────────┐
        │  DocumentEmbedder   │  ← Ollama nomic-embed-text
        │  (Ollama / OpenAI)  │     or OpenAI text-embedding-3-small
        └──────────┬──────────┘
                   │
        ┌──────────▼──────────┐        ┌──────────────┐
        │  ChromaDB           │        │  Data Lake   │
        │  (vector store)     │        │  (local FS / │
        │  time-weighted      │        │   MinIO)     │
        │  re-ranking         │        └──────────────┘
        └─────────────────────┘

APScheduler: email poll (5 min) · news poll (15 min) · vacuum (weekly)
```

### Time-weighted scoring

Retrieved documents are re-ranked using:

```
score = semantic_similarity × exp(−λ × days_since_publish)
```

Each category has a tuned λ (decay rate):
- `alertas_criticos`: λ=0.30 (stale after ~3 days)
- `macro_juros`: λ=0.10 (relevant for ~10 days)
- `equity_research`: λ=0.05 (relevant for ~3 weeks)

---

## Cost Estimate

| Usage | Model | Est. monthly cost |
|-------|-------|-------------------|
| 100 queries/day | Ollama local | $0 |
| 100 queries/day | gpt-4o-mini (fallback) | ~$5–15 |
| Email classification | gpt-4o-mini (20 tok/email) | ~$0.01 per 100 emails |
| Embeddings | nomic-embed-text (Ollama) | $0 |
| Embeddings | text-embedding-3-small (fallback) | ~$0.02 per 1M tokens |

> Running Ollama locally is free and keeps all data on your machine.

---

## API Reference

Once running, visit `http://localhost:8000/docs` for the interactive Swagger UI.

```
GET  /health          — system status (no auth)
POST /query           — ask a question (Bearer: X-API-Key)
POST /ingest/email    — manual email ingestion trigger
POST /ingest/news     — manual news ingestion trigger
```

---

## Development

```bash
# Run tests
pytest tests/ -v

# Run integration tests (requires running ChromaDB)
NUTRI_INTEGRATION_TESTS=1 pytest tests/ -v

# API only (with hot-reload)
uvicorn api.main:app --reload

# Bot only
python -m bot.telegram_bot
```

---

## Deploy no Replit

1. Importe o repo em [replit.com/new](https://replit.com/new) → "Import from GitHub" → `borismolt/nutri-agent`
2. No Replit, vá em **Secrets** e configure:
   ```
   DATABASE_URL      = postgresql://user:pass@host/db   ← Neon.tech free tier
   JWT_SECRET_KEY    = <32 bytes aleatórios>
   OPENAI_API_KEY    = sk-...
   TELEGRAM_BOT_TOKEN = ...
   TELEGRAM_ALLOWED_USERS = [seu_id]
   CORS_ORIGINS      = ["https://nutri-agent.replit.app"]  ← sua URL Replit
   ```
3. Clique em **Run** — o `start.sh` instala deps, faz build do React e sobe a API
4. Acesse a URL do Replit → tela de cadastro → crie sua conta

### Banco de dados (Neon.tech — grátis)
1. Acesse [neon.tech](https://neon.tech) → Create project
2. Copie a `Connection string` → cole em `DATABASE_URL` nos Secrets do Replit
3. As tabelas são criadas automaticamente no primeiro boot

### Estrutura do sistema
```
/ (React SPA)          — Login, Cadastro, Dashboard, Query, Ingestão, Settings
/auth/*                — JWT register/login/refresh/me
/api/query             — Perguntas em linguagem natural → RAG + LLM
/api/ingest/*          — Ingestão de email e notícias
/api/admin/*           — Gestão de usuários (admin only)
/health                — Status da API, DB, Ollama, ChromaDB
```
