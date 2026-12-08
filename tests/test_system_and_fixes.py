"""Regression tests for backend fixes and new frontend-supporting endpoints."""

from __future__ import annotations

from unittest.mock import Mock

from fastapi.testclient import TestClient

from app.api.dependencies import (
    _AUTO_TRADER_CONFIG,
    get_analysis_service,
    get_market_data_service,
)
from app.database.session import get_db
from app.main import app

client = TestClient(app)


def test_readiness_and_system_status(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json()["status"] == "ready"
        assert ready.json()["database"] == "connected"
        assert "auth_required" in ready.json()

        sys_resp = client.get("/api/v1/system/status")
        assert sys_resp.status_code == 200
        body = sys_resp.json()
        assert body["database"] == "connected"
        assert "risk_limits" in body
        assert body["risk_limits"]["max_open_positions"] >= 1
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_analysis_signals_endpoint_returns_list(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        resp = client.get("/api/v1/analysis/signals?limit=10")
        assert resp.status_code == 200
        assert resp.json() == []
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_market_history_timeframe_uses_timeframe_map():
    service = Mock()
    service.fetch_and_store.return_value = {
        "ticker": "AAPL",
        "data": [
            {
                "timestamp": "2025-01-02T14:30:00+00:00",
                "open": 100.0,
                "high": 102.0,
                "low": 99.0,
                "close": 101.0,
                "volume": 5000,
            }
        ],
    }
    app.dependency_overrides[get_market_data_service] = lambda: service
    try:
        resp = client.get("/api/v1/market-data/AAPL/history?timeframe=1d")
        assert resp.status_code == 200
        assert resp.json()["count"] == 1
        service.fetch_and_store.assert_called_once_with("AAPL", period="1d", interval="5m")
    finally:
        app.dependency_overrides.pop(get_market_data_service, None)


def test_auto_trading_persists_decisions_across_requests(db_session):
    svc = Mock()
    svc.analyze_ticker.return_value = {
        "ticker": "MSFT",
        "ensemble": {"ticker": "MSFT", "signal": "HOLD", "confidence": 0.5, "score": 0.0},
        "signals": [],
    }
    saved = dict(_AUTO_TRADER_CONFIG)
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_analysis_service] = lambda: svc
    try:
        _AUTO_TRADER_CONFIG["decisions"] = []
        _AUTO_TRADER_CONFIG["watchlist"] = ["MSFT"]
        run_resp = client.post("/api/v1/auto-trading/run-cycle")
        assert run_resp.status_code == 200
        assert len(run_resp.json()["decisions"]) == 1

        list_resp = client.get("/api/v1/auto-trading/decisions")
        assert list_resp.status_code == 200
        assert len(list_resp.json()) == 1
        assert list_resp.json()[0]["ticker"] == "MSFT"
    finally:
        _AUTO_TRADER_CONFIG.update(saved)
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_analysis_service, None)
