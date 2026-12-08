"""Tests for the auto-trading engine and its safety guards."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from unittest.mock import Mock

import pytest

from app.auto_trading.auto_trader import AutoTrader, AutoTraderDecision


@pytest.fixture
def trading_agent() -> Mock:
    agent = Mock()
    agent.get_portfolio.return_value = {
        "cash": Decimal("50000"),
        "equity": Decimal("100000"),
        "positions": [],
        "realized_pnl_today": Decimal("0"),
    }
    agent.list_portfolios.return_value = [{"name": "default"}]
    return agent


@pytest.fixture
def analysis_service() -> Mock:
    svc = Mock()
    svc.analyze_ticker.return_value = {
        "ticker": "AAPL",
        "ensemble": {"signal": "BUY", "confidence": 0.8, "score": 0.5},
    }
    return svc


def test_buy_decision_when_signal_buy_and_guards_pass(trading_agent, analysis_service):
    trader = AutoTrader(
        session=None,
        trading_agent=trading_agent,
        analysis_service=analysis_service,
        watchlist=["AAPL"],
        dry_run=False,
    )
    decisions = trader.run_cycle()
    aapl = decisions["AAPL"]
    assert aapl.action == "BUY"
    assert aapl.confidence == 0.8


def test_hold_when_signal_not_buy(trading_agent):
    analysis_service = Mock()
    analysis_service.analyze_ticker.return_value = {
        "ticker": "MSFT",
        "ensemble": {"signal": "HOLD", "confidence": 0.5, "score": 0.0},
    }
    trader = AutoTrader(
        session=None,
        trading_agent=trading_agent,
        analysis_service=analysis_service,
        watchlist=["MSFT"],
        dry_run=False,
    )
    decisions = trader.run_cycle()
    assert decisions["MSFT"].action == "HOLD"


def test_kill_switch_blocks_all_trades(trading_agent, analysis_service):
    trader = AutoTrader(
        session=None,
        trading_agent=trading_agent,
        analysis_service=analysis_service,
        watchlist=["AAPL"],
        dry_run=False,
        kill_switch=True,
    )
    decisions = trader.run_cycle()
    assert decisions["AAPL"].action == "HOLD"
    assert decisions["AAPL"].reason == "kill_switch"


def test_dry_run_logs_decision_without_executing(trading_agent, analysis_service):
    trader = AutoTrader(
        session=None,
        trading_agent=trading_agent,
        analysis_service=analysis_service,
        watchlist=["AAPL"],
        dry_run=True,
    )
    decisions = trader.run_cycle()
    assert decisions["AAPL"].action == "BUY"
    assert decisions["AAPL"].dry_run is True
    trading_agent.execute.assert_not_called()


def test_max_daily_trades_limit(trading_agent):
    analysis_service = Mock()
    analysis_service.analyze_ticker.return_value = {
        "ticker": "AAPL",
        "ensemble": {"signal": "BUY", "confidence": 0.8, "score": 0.5},
    }
    trader = AutoTrader(
        session=None,
        trading_agent=trading_agent,
        analysis_service=analysis_service,
        watchlist=["AAPL"],
        dry_run=False,
        max_daily_trades=1,
    )
    trader.run_cycle()  # 1st trade OK
    trader.run_cycle()  # 2nd should be blocked
    # Second cycle: AAPL already has a position? No - positions empty. But max daily trades hit.
    # Find AAPL decision in second cycle - we need to run and check the last cycle's decision.
    # Re-run fresh to count: first cycle buys, second blocked by daily limit.
    decisions = trader.run_cycle()
    assert decisions["AAPL"].action == "HOLD"
    assert decisions["AAPL"].reason == "max_daily_trades"
