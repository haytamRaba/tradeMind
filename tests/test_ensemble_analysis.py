"""Tests for the analysis ensemble aggregator."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.analysis.ensemble import EnsembleAnalyzer


def _signals() -> list[dict]:
    return [
        {"ticker": "AAPL", "method": "technical", "signal": "BUY", "confidence": 0.8},
        {"ticker": "AAPL", "method": "fundamental", "signal": "BUY", "confidence": 0.7},
        {"ticker": "AAPL", "method": "sentiment", "signal": "HOLD", "confidence": 0.5},
        {"ticker": "AAPL", "method": "macro", "signal": "BUY", "confidence": 0.6},
        {"ticker": "AAPL", "method": "ml", "signal": "BUY", "confidence": 0.65},
        {"ticker": "AAPL", "method": "orderflow", "signal": "HOLD", "confidence": 0.5},
    ]


def test_ensemble_buy_when_majority_buy():
    ensemble = EnsembleAnalyzer()
    result = ensemble.aggregate("AAPL", _signals())
    assert result["signal"] == "BUY"
    assert result["ticker"] == "AAPL"
    assert 0.0 <= result["confidence"] <= 1.0
    assert "method_votes" in result


def test_ensemble_sell_when_majority_sell():
    signals = [
        {"ticker": "TSLA", "method": "technical", "signal": "SELL", "confidence": 0.8},
        {"ticker": "TSLA", "method": "fundamental", "signal": "SELL", "confidence": 0.7},
        {"ticker": "TSLA", "method": "sentiment", "signal": "SELL", "confidence": 0.6},
        {"ticker": "TSLA", "method": "macro", "signal": "HOLD", "confidence": 0.5},
        {"ticker": "TSLA", "method": "ml", "signal": "SELL", "confidence": 0.6},
        {"ticker": "TSLA", "method": "orderflow", "signal": "HOLD", "confidence": 0.5},
    ]
    ensemble = EnsembleAnalyzer()
    result = ensemble.aggregate("TSLA", signals)
    assert result["signal"] == "SELL"


def test_ensemble_hold_when_split():
    signals = [
        {"ticker": "MSFT", "method": "technical", "signal": "BUY", "confidence": 0.6},
        {"ticker": "MSFT", "method": "fundamental", "signal": "SELL", "confidence": 0.6},
        {"ticker": "MSFT", "method": "sentiment", "signal": "HOLD", "confidence": 0.5},
        {"ticker": "MSFT", "method": "macro", "signal": "HOLD", "confidence": 0.5},
        {"ticker": "MSFT", "method": "ml", "signal": "HOLD", "confidence": 0.5},
        {"ticker": "MSFT", "method": "orderflow", "signal": "HOLD", "confidence": 0.5},
    ]
    ensemble = EnsembleAnalyzer()
    result = ensemble.aggregate("MSFT", signals)
    assert result["signal"] == "HOLD"


def test_ensemble_empty_returns_hold():
    ensemble = EnsembleAnalyzer()
    result = ensemble.aggregate("NONE", [])
    assert result["signal"] == "HOLD"
    assert result["confidence"] == 0.0
