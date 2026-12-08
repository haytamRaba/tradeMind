"""Tests for the sentiment analysis agent."""

from __future__ import annotations

from typing import Any
from unittest.mock import Mock

import pytest

from app.analysis.sentiment import SentimentAnalysisAgent


@pytest.fixture
def provider() -> Mock:
    p = Mock()
    p.fetch_news.return_value = [
        "Apple beats earnings estimates on strong iPhone demand",
        "Apple shares rally after record services revenue",
        "Analysts upgrade Apple to buy on AI upside",
    ]
    return p


def test_positive_headlines_yield_buy(provider):
    agent = SentimentAnalysisAgent(provider=provider)
    signal = agent.analyze("AAPL")
    assert signal["signal"] == "BUY"
    assert signal["method"] == "sentiment"
    assert 0.0 <= signal["confidence"] <= 1.0


def test_negative_headlines_yield_sell():
    p = Mock()
    p.fetch_news.return_value = [
        "Apple misses earnings and cuts guidance",
        "Apple faces lawsuit and regulatory probe",
        "Apple revenue declines on weak China demand",
    ]
    agent = SentimentAnalysisAgent(provider=p)
    signal = agent.analyze("AAPL")
    assert signal["signal"] == "SELL"


def test_mixed_headlines_yield_hold():
    p = Mock()
    p.fetch_news.return_value = [
        "Apple announces new product launch",
        "Apple shares flat ahead of earnings",
        "Apple CFO says outlook unchanged",
    ]
    agent = SentimentAnalysisAgent(provider=p)
    signal = agent.analyze("AAPL")
    assert signal["signal"] == "HOLD"


def test_no_headlines_returns_hold_low_confidence():
    p = Mock()
    p.fetch_news.return_value = []
    agent = SentimentAnalysisAgent(provider=p)
    signal = agent.analyze("AAPL")
    assert signal["signal"] == "HOLD"
    assert signal["confidence"] < 0.4


def test_analyze_persists_to_database(db_session):
    from app.database.repositories import StockRepository
    from app.analysis.signals import AnalysisSignalRepository

    stock_repo = StockRepository(db_session)
    stock = stock_repo.create_or_get(
        symbol="MSFT",
        name="Microsoft",
        exchange="NASDAQ",
        sector="Technology",
        currency="USD",
        country="US",
    )

    p = Mock()
    p.fetch_news.return_value = [
        "Microsoft beats earnings on Azure growth",
        "Microsoft stock rallies to new high",
    ]
    agent = SentimentAnalysisAgent(provider=p, session=db_session, stock_id=stock.id)
    signal = agent.analyze("MSFT")

    persisted = AnalysisSignalRepository(db_session).list_for_ticker("MSFT")
    assert len(persisted) == 1
    assert persisted[0]["method"] == "sentiment"
    assert persisted[0]["signal"] == signal["signal"]
