"""Analysis API route tests."""

from __future__ import annotations

from unittest.mock import Mock

from fastapi.testclient import TestClient

from app.api.dependencies import get_analysis_service
from app.main import app

client = TestClient(app)


def _override_service(result):
    svc = Mock()
    svc.analyze_ticker.return_value = result
    app.dependency_overrides[get_analysis_service] = lambda: svc
    return svc

def _clear():
    app.dependency_overrides.pop(get_analysis_service, None)


def test_analyze_ticker_returns_ensemble():
    result = {
        "ticker": "MSFT",
        "ensemble": {
            "ticker": "MSFT",
            "signal": "BUY",
            "confidence": 0.72,
            "score": 0.34,
            "method_votes": {
                "technical": {"signal": "BUY", "confidence": 0.8, "weight": 0.25},
                "fundamental": {"signal": "BUY", "confidence": 0.7, "weight": 0.2},
            },
        },
        "signals": [
            {"ticker": "MSFT", "method": "technical", "signal": "BUY", "confidence": 0.8},
            {"ticker": "MSFT", "method": "fundamental", "signal": "BUY", "confidence": 0.7},
        ],
    }
    _override_service(result)
    try:
        resp = client.get("/api/v1/analysis/MSFT")
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["ticker"] == "MSFT"
        assert body["ensemble"]["signal"] == "BUY"
        assert body["ensemble"]["confidence"] == 0.72
        assert len(body["signals"]) == 2
    finally:
        _clear()


def test_scan_watchlist_ranked():
    def analyze_side_effect(ticker):
        signal = "BUY" if ticker == "MSFT" else "SELL"
        score = 0.5 if ticker == "MSFT" else -0.5
        return {
            "ticker": ticker,
            "ensemble": {"ticker": ticker, "signal": signal, "confidence": 0.7, "score": score},
        }

    svc = Mock()
    svc.analyze_ticker.side_effect = analyze_side_effect
    app.dependency_overrides[get_analysis_service] = lambda: svc
    try:
        resp = client.get("/api/v1/analysis/scan?watchlist=MSFT,TSLA")
        assert resp.status_code == 200, resp.text
        body = resp.json()
        results = body["results"]
        assert [r["ticker"] for r in results] == ["MSFT", "TSLA"]
        assert results[0]["signal"] == "BUY"
        assert results[1]["signal"] == "SELL"
    finally:
        _clear()


def test_scan_rejects_empty_watchlist():
    _override_service({"ticker": "X", "ensemble": {"ticker": "X", "signal": "HOLD", "confidence": 0, "score": 0}})
    try:
        resp = client.get("/api/v1/analysis/scan?watchlist=")
        assert resp.status_code == 400
    finally:
        _clear()
