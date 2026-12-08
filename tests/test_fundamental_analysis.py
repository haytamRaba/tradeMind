"""Tests for the fundamental analysis agent."""

from __future__ import annotations

from typing import Any
from unittest.mock import Mock

import pytest

from app.analysis.fundamental import FundamentalAnalysisAgent


@pytest.fixture
def fundamentals() -> dict[str, Any]:
    return {
        "ticker": "AAPL",
        "name": "Apple Inc.",
        "sector": "Technology",
        "industry": "Consumer Electronics",
        "currency": "USD",
        "market_cap": 3_000_000_000_000,
        "current_price": 175.0,
        "trailing_pe": 28.0,
        "forward_pe": 25.0,
        "price_to_book": 45.0,
        "profit_margin": 0.25,
        "operating_margin": 0.30,
        "revenue_growth": 0.05,
        "earnings_growth": 0.08,
        "debt_to_equity": 1.2,
        "return_on_equity": 0.45,
        "free_cash_flow": 100_000_000_000,
        "dividend_yield": 0.005,
        "beta": 1.2,
        "target_mean_price": 200.0,
        "recommendation_key": "buy",
    }


def test_strong_fundamentals_yield_buy(fundamentals):
    agent = FundamentalAnalysisAgent()
    signal = agent.analyze(fundamentals)
    assert signal["signal"] == "BUY"
    assert 0.0 <= signal["confidence"] <= 1.0
    assert signal["method"] == "fundamental"
    assert signal["ticker"] == "AAPL"


def test_weak_fundamentals_yield_sell(fundamentals):
    weak = dict(
        fundamentals,
        trailing_pe=90.0,
        profit_margin=-0.10,
        debt_to_equity=5.0,
        revenue_growth=-0.10,
        earnings_growth=-0.05,
        return_on_equity=-0.05,
        recommendation_key="sell",
    )
    agent = FundamentalAnalysisAgent()
    signal = agent.analyze(weak)
    assert signal["signal"] == "SELL"


def test_neutral_fundamentals_yield_hold(fundamentals):
    neutral = dict(
        fundamentals,
        trailing_pe=20.0,
        profit_margin=0.12,
        debt_to_equity=0.5,
        revenue_growth=0.02,
        earnings_growth=0.03,
        return_on_equity=0.12,
        recommendation_key="hold",
    )
    agent = FundamentalAnalysisAgent()
    signal = agent.analyze(neutral)
    assert signal["signal"] == "HOLD"


def test_missing_data_returns_hold_with_low_confidence():
    agent = FundamentalAnalysisAgent()
    signal = agent.analyze({"ticker": "TSLA", "current_price": 200.0})
    assert signal["signal"] == "HOLD"
    assert signal["confidence"] < 0.4


def test_analyze_persists_to_database(db_session, fundamentals):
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

    agent = FundamentalAnalysisAgent(session=db_session, stock_id=stock.id)
    signal = agent.analyze(fundamentals | {"ticker": "MSFT"})

    persisted = AnalysisSignalRepository(db_session).list_for_ticker("MSFT")
    assert len(persisted) == 1
    assert persisted[0]["signal"] == signal["signal"]
    assert persisted[0]["method"] == "fundamental"
    assert persisted[0]["ticker"] == "MSFT"
