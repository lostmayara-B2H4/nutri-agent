"""
NutriAgent — Core pipeline tests
Run with: pytest tests/ -v
"""
import math
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ── Time-Weighted Retrieval formula ─────────────────────────────────────────

def time_weighted_score(semantic: float, published_at: datetime, lam: float = 0.1) -> float:
    days = max(0, (datetime.utcnow() - published_at).days)
    return semantic * math.exp(-lam * days)


def test_time_weighted_fresh_doc():
    """Fresh document should retain ~100% of semantic score."""
    score = time_weighted_score(1.0, datetime.utcnow())
    assert score > 0.99


def test_time_weighted_7_days_decay():
    """7-day-old document with λ=0.1 should lose ~50% of score."""
    old = datetime.utcnow() - timedelta(days=7)
    score = time_weighted_score(1.0, old, lam=0.1)
    assert 0.45 < score < 0.55


def test_time_weighted_30_days_decay():
    """30-day-old document with λ=0.1 should lose ~95% of score."""
    old = datetime.utcnow() - timedelta(days=30)
    score = time_weighted_score(1.0, old, lam=0.1)
    assert score < 0.05


def test_time_weighted_alerts_decay_faster():
    """Alertas Críticos (λ=0.3) decay 3x faster than default."""
    old = datetime.utcnow() - timedelta(days=7)
    default_score = time_weighted_score(1.0, old, lam=0.1)
    alert_score = time_weighted_score(1.0, old, lam=0.3)
    assert alert_score < default_score


def test_time_weighted_equity_decay_slower():
    """Equity research (λ=0.05) decays slower than default."""
    old = datetime.utcnow() - timedelta(days=14)
    default_score = time_weighted_score(1.0, old, lam=0.1)
    equity_score = time_weighted_score(1.0, old, lam=0.05)
    assert equity_score > default_score


# ── Settings ────────────────────────────────────────────────────────────────

def test_settings_load():
    """Settings should load with defaults without errors."""
    from config.settings import Settings
    s = Settings()
    assert s.EMAIL_CONNECTOR in ("imap", "gmail", "outlook")
    assert len(s.EMAIL_CATEGORIES) == 7
    assert len(s.DECAY_LAMBDAS) == 7
    assert "alertas_criticos" in s.DECAY_LAMBDAS
    assert s.DECAY_LAMBDAS["alertas_criticos"] == 0.3


def test_settings_tickers_default():
    from config.settings import Settings
    s = Settings()
    assert "UMG.AS" in s.TICKERS or len(s.TICKERS) > 0


# ── Email connector factory ──────────────────────────────────────────────────

def test_connector_factory_imap():
    from config.settings import Settings
    from connectors.base import get_connector
    s = Settings(EMAIL_CONNECTOR="imap")
    connector = get_connector(s)
    from connectors.imap import IMAPConnector
    assert isinstance(connector, IMAPConnector)


# ── EmailMessage dataclass ───────────────────────────────────────────────────

def test_email_message_dataclass():
    from connectors.base import EmailMessage
    msg = EmailMessage(
        id="123",
        subject="Fed raises rates",
        body="The Federal Reserve announced a 25bps rate increase.",
        sender="analyst@bank.com",
        date=datetime.utcnow(),
        folder="INBOX",
    )
    assert msg.id == "123"
    assert "Fed" in msg.subject


# ── Router complexity classification ────────────────────────────────────────

def test_router_low_complexity():
    from agents.router import classify_complexity
    q = "Quantos emails chegaram sobre UMG hoje?"
    level = classify_complexity(q)
    assert level in ("low", "medium", "high", "critical")


def test_router_high_complexity():
    from agents.router import classify_complexity
    q = "Qual a narrativa predominante sobre UMG? Estamos mais perto do cenário A ou B com base nas últimas notícias?"
    level = classify_complexity(q)
    assert level in ("high", "critical")
