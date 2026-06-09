# NutriAgent — Full-Stack Build (v2)

Build on top of the existing codebase. Add: PostgreSQL database, full auth system, React frontend, user management, and Replit deployment config.

## Target: Replit deployment
- Single repo, one click deploy on Replit
- PostgreSQL via DATABASE_URL env var (Neon.tech free tier)
- Frontend: React + Vite, built to backend/static/, served by FastAPI
- Entry: `python main.py` starts everything

## Existing code (DO NOT break)
- connectors/, pipeline/, agents/, collectors/, config/, scheduler/ — KEEP AS-IS
- api/main.py — EXTEND (add routers, auth middleware, serve static)
- config/settings.py — EXTEND (add DB_URL, JWT vars)

---

## DATABASE MODELS — backend/models/

### backend/models/__init__.py
```python
from .base import Base
from .user import User
from .tenant import Tenant
from .document import Document
from .query_log import QueryLog
from .ingestion_run import IngestionRun
```

### backend/models/base.py
```python
from sqlalchemy.orm import DeclarativeBase
import uuid
from sqlalchemy import Column, DateTime, func
from sqlalchemy.dialects.postgresql import UUID

class Base(DeclarativeBase):
    pass

class TimestampMixin:
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
```

### backend/models/tenant.py
```python
# Tenant = one investor/client instance
# Fields: id, name, slug, plan (free/pro), is_active, settings_json
# settings_json: tickers, categories, email_connector type
```

### backend/models/user.py
```python
# Fields: id, tenant_id (FK), email, hashed_password, full_name, role (admin/analyst/viewer), is_active, last_login
# Roles: admin can manage users; analyst can query+ingest; viewer can query only
```

### backend/models/document.py
```python
# Tracks what's been ingested
# Fields: id, tenant_id, source (email/news/twitter), ticker, category, title, body_preview (300 chars), source_id (dedup), ingested_at, chroma_id
```

### backend/models/query_log.py
```python
# Every query = 1 row
# Fields: id, tenant_id, user_id, question, answer, model_used (local/cloud), tokens_used, latency_ms, created_at
```

### backend/models/ingestion_run.py
```python
# Fields: id, tenant_id, source_type, status (running/success/failed), items_ingested, error_msg, started_at, finished_at
```

---

## DATABASE — backend/database.py

```python
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from config.settings import settings

engine = create_async_engine(
    settings.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://"),
    echo=False,
    pool_size=5,
    max_overflow=10,
)

AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

async def create_tables():
    from backend.models import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
```

---

## AUTH — backend/routers/auth.py

Full JWT auth:
- `POST /auth/register` — create user + tenant (first user = admin)
- `POST /auth/login` — returns access_token (15min) + refresh_token (7d, HttpOnly cookie)
- `POST /auth/refresh` — exchange refresh token for new access token
- `POST /auth/logout` — clear cookie
- `GET /auth/me` — current user info

Use:
- `passlib[bcrypt]` for password hashing
- `python-jose[cryptography]` for JWT
- Settings: JWT_SECRET_KEY (random 32 bytes), JWT_ALGORITHM=HS256

Middleware: `get_current_user(token: str) -> User` dependency for all protected routes.

---

## API ROUTERS

### backend/routers/query.py
- `POST /api/query` — protected, logs to query_log table
  - body: {question: str, ticker: str | None, history: bool}
  - calls agents/router.py
  - saves QueryLog row
  - returns: {answer, sources, model_used, latency_ms, query_id}

### backend/routers/ingest.py
- `POST /api/ingest/email` — trigger email ingestion (admin/analyst only)
- `POST /api/ingest/news` — trigger news ingestion
- `GET /api/ingest/runs` — list recent IngestionRun rows (paginated)
- `GET /api/ingest/runs/{id}` — single run detail

### backend/routers/admin.py
- `GET /api/admin/users` — list users (admin only)
- `POST /api/admin/users` — create user
- `PATCH /api/admin/users/{id}` — update user (role, is_active)
- `DELETE /api/admin/users/{id}` — deactivate user
- `GET /api/admin/stats` — query count, doc count, ingestion count, cost estimate

### backend/routers/health.py
- `GET /health` — {status, version, db: ok/error, ollama: ok/error, chroma: ok/error}

---

## UPDATED api/main.py

```python
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
import os

from backend.database import create_tables
from backend.routers import auth, query, ingest, admin, health

@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_tables()
    yield

app = FastAPI(title="NutriAgent", version="2.0", lifespan=lifespan)

# Routers
app.include_router(health.router)
app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(query.router, prefix="/api", tags=["query"])
app.include_router(ingest.router, prefix="/api", tags=["ingest"])
app.include_router(admin.router, prefix="/api", tags=["admin"])

# Serve React frontend
STATIC_DIR = "frontend/dist"
if os.path.exists(STATIC_DIR):
    app.mount("/assets", StaticFiles(directory=f"{STATIC_DIR}/assets"), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        index = f"{STATIC_DIR}/index.html"
        return FileResponse(index)
```

---

## FRONTEND — React + Vite + TypeScript

### frontend/package.json
```json
{
  "name": "nutri-agent-ui",
  "private": true,
  "version": "2.0.0",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.3.0",
    "react-dom": "^18.3.0",
    "react-router-dom": "^6.23.0",
    "axios": "^1.7.0",
    "@tanstack/react-query": "^5.40.0",
    "recharts": "^2.12.0",
    "lucide-react": "^0.395.0",
    "clsx": "^2.1.0"
  },
  "devDependencies": {
    "@types/react": "^18.3.0",
    "@types/react-dom": "^18.3.0",
    "typescript": "^5.4.0",
    "vite": "^5.3.0",
    "@vitejs/plugin-react": "^4.3.0",
    "tailwindcss": "^3.4.0",
    "postcss": "^8.4.0",
    "autoprefixer": "^10.4.0"
  }
}
```

### frontend/vite.config.ts
- dev proxy: /api, /auth → http://localhost:8000
- build outDir: dist

### frontend/src/main.tsx
- React 18 createRoot
- BrowserRouter
- QueryClientProvider
- AuthProvider (context)

### Pages to build:

**frontend/src/pages/Login.tsx**
- Email + password form
- POST /auth/login
- On success: redirect to /dashboard
- Link to /register

**frontend/src/pages/Register.tsx**
- Full name + email + password + confirm password
- POST /auth/register
- First user becomes admin of new tenant
- On success: redirect to /dashboard

**frontend/src/pages/Dashboard.tsx**
- Cards: total queries today, documents indexed, last ingestion status, cost estimate
- Recent queries list (last 10 from /api/admin/stats)
- Quick query input at top
- System health indicators (Ollama status, ChromaDB status)

**frontend/src/pages/Query.tsx**
- Large text input: "Ask anything about your tracked assets"
- Ticker filter dropdown (from settings)
- Submit → POST /api/query
- Response displayed as formatted markdown card:
  - Answer text
  - Sources list (collapsible)
  - Model used badge (🟢 Local / ☁️ Cloud)
  - Latency badge
- Query history sidebar (last 20, clickable to reload)

**frontend/src/pages/Settings.tsx**
- Tabs: Profile | Email Connector | Tickers | Categories | Team
- Profile tab: update full_name, email, password
- Email Connector tab: form to configure IMAP/Gmail/Outlook (saves to tenant settings)
- Tickers tab: add/remove tickers (chips input)
- Categories tab: rename the 7 categories + adjust decay lambdas (sliders)
- Team tab (admin only): list users, invite, change roles, deactivate

**frontend/src/pages/Ingestion.tsx**
- "Ingest Now" buttons: Email / News / All
- Ingestion runs table: source, status, items, duration, timestamp
- Auto-refresh every 30s when a run is in progress

### Layout:
**frontend/src/components/Layout.tsx**
- Sidebar nav: Dashboard | Query | Ingestion | Settings
- Top bar: tenant name, user menu (profile, logout)
- Dark theme (#1a1a2e background, #16213e sidebar, #00d4ff accent)

### API client:
**frontend/src/api/client.ts**
- axios instance with base URL
- Request interceptor: add Authorization: Bearer <token> from localStorage
- Response interceptor: on 401, try /auth/refresh, retry; on fail redirect to /login

---

## REPLIT CONFIG

### .replit
```toml
run = "bash start.sh"
entrypoint = "main.py"
modules = ["python-3.11", "nodejs-20"]

[nix]
channel = "stable-23_11"

[deployment]
run = ["bash", "start.sh"]
deploymentTarget = "cloudrun"

[[ports]]
localPort = 8000
externalPort = 80
```

### replit.nix
```nix
{ pkgs }: {
  deps = [
    pkgs.python311
    pkgs.python311Packages.pip
    pkgs.nodejs_20
    pkgs.nodePackages.npm
    pkgs.postgresql
  ];
}
```

### start.sh
```bash
#!/bin/bash
set -e

echo "=== NutriAgent v2 starting ==="

# Install Python deps
pip install -q -r requirements.txt

# Build frontend (only if node_modules exists or package.json present)
if [ -f "frontend/package.json" ]; then
  echo "Building frontend..."
  cd frontend
  npm install --silent
  npm run build
  cd ..
  echo "Frontend built."
fi

# Create data dirs
mkdir -p data/chroma data/lake

# Start FastAPI
echo "Starting NutriAgent API on :8000"
python main.py
```

### main.py (root — Replit entry point)
```python
import uvicorn
from api.main import app

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

---

## UPDATED requirements.txt
Add to existing:
```
sqlalchemy[asyncio]>=2.0.0
asyncpg>=0.29.0
alembic>=1.13.0
passlib[bcrypt]>=1.7.4
python-jose[cryptography]>=3.3.0
python-multipart>=0.0.9
```

---

## UPDATED config/settings.py
Add:
```python
# Database
DATABASE_URL: str = "postgresql://user:pass@localhost/nutri"  # Override in .env

# Auth
JWT_SECRET_KEY: str = "change-this-to-random-32-bytes"
JWT_ALGORITHM: str = "HS256"
JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
```

---

## GIT WORKFLOW
- Commit after each major section:
  - "feat: add database models (User, Tenant, Document, QueryLog, IngestionRun)"
  - "feat: add JWT auth system (register, login, refresh)"
  - "feat: add API routers (query, ingest, admin, health)"
  - "feat: add React frontend (Login, Register, Dashboard, Query, Settings)"
  - "feat: add Replit deployment config (start.sh, .replit, replit.nix)"
  - "feat: update requirements.txt and settings for full stack"
- Push after each commit

## WHEN DONE
Run:
openclaw system event --text "NutriAgent v2 COMPLETO — full stack com frontend React + PostgreSQL + auth em borismolt/nutri-agent" --mode now
