"""Auto-trading API route tests."""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import Mock

from fastapi.testclient import TestClient

from app.api.dependencies import get_auto_trader, persist_auto_trader_config
from app.auto_trading.auto_trader import AutoTraderDecision
from app.main import app

client = TestClient(app)


def _make_trader() -> Mock:
    trader = Mock()
    trader.watchlist = ["MSFT", "AAPL"]
    trader.dry_run = True
    trader.kill_switch = False
    trader.max_daily_trades = 5
    trader.cooldown_minutes = 60
    trader.max_positions = 10
    trader.enabled = True
    trader.daily_trade_count = 0
    trader.last_trade_time = {}
    trader.decisions = [
        AutoTraderDecision(
            ticker="AAPL", action="BUY", confidence=0.8, reason="executed",
            signal="BUY", score=0.5, dry_run=True, executed=False, order_id=None,
        )
    ]

    def status():
        return {
            "enabled": trader.enabled,
            "kill_switch": trader.kill_switch,
            "dry_run": trader.dry_run,
            "watchlist": trader.watchlist,
            "daily_trade_count": trader.daily_trade_count,
            "max_daily_trades": trader.max_daily_trades,
            "max_positions": trader.max_positions,
        }

    trader.status.side_effect = status
    trader.enable.side_effect = lambda: setattr(trader, "enabled", True)
    trader.disable.side_effect = lambda: setattr(trader, "enabled", False)
    trader.switch_kill.side_effect = lambda on: setattr(trader, "kill_switch", bool(on))
    trader.run_cycle.return_value = {
        "AAPL": AutoTraderDecision(
            ticker="AAPL", action="BUY", confidence=0.8, reason="executed",
            signal="BUY", score=0.5, dry_run=True, executed=False, order_id=None,
        )
    }
    return trader


def _override(trader):
    app.dependency_overrides[get_auto_trader] = lambda: trader
    return trader


def _clear():
    app.dependency_overrides.pop(get_auto_trader, None)


def test_status():
    trader = _make_trader()
    _override(trader)
    try:
        resp = client.get("/api/v1/auto-trading/status")
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["enabled"] is True
        assert body["kill_switch"] is False
    finally:
        _clear()


def test_enable_and_disable():
    trader = _make_trader()
    _override(trader)
    try:
        resp = client.post("/api/v1/auto-trading/enable")
        assert resp.status_code == 200
        assert resp.json()["enabled"] is True
        resp = client.post("/api/v1/auto-trading/disable")
        assert resp.status_code == 200
        assert resp.json()["enabled"] is False
    finally:
        _clear()


def test_kill_switch():
    trader = _make_trader()
    _override(trader)
    try:
        resp = client.post("/api/v1/auto-trading/kill-switch", json={"on": True})
        assert resp.status_code == 200
        assert resp.json()["kill_switch"] is True
        trader.switch_kill.assert_called_with(True)
    finally:
        _clear()


def test_run_cycle():
    trader = _make_trader()
    _override(trader)
    try:
        resp = client.post("/api/v1/auto-trading/run-cycle")
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert len(body["decisions"]) == 1
        assert body["decisions"][0]["ticker"] == "AAPL"
        assert body["decisions"][0]["action"] == "BUY"
    finally:
        _clear()


def test_decisions():
    trader = _make_trader()
    _override(trader)
    try:
        resp = client.get("/api/v1/auto-trading/decisions")
        assert resp.status_code == 200
        body = resp.json()
        assert len(body) == 1
        assert body[0]["ticker"] == "AAPL"
    finally:
        _clear()
