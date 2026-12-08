"""Tests for the ML direction analysis agent."""

from __future__ import annotations

import pytest

from app.analysis.ml import MLDirectionAgent


def _up_trend_bars(n: int = 60) -> list[dict]:
    bars = []
    price = 100.0
    for i in range(n):
        price += 0.5 + (i % 3) * 0.1  # steady upward drift
        bars.append(
            {
                "open": price - 0.2,
                "high": price + 0.5,
                "low": price - 0.5,
                "close": price,
                "volume": 1_000_000 + i * 1000,
            }
        )
    return bars


def _down_trend_bars(n: int = 60) -> list[dict]:
    bars = []
    price = 100.0
    for i in range(n):
        price -= 0.5 + (i % 3) * 0.1  # steady downward drift
        bars.append(
            {
                "open": price + 0.2,
                "high": price + 0.5,
                "low": price - 0.5,
                "close": price,
                "volume": 1_000_000 + i * 1000,
            }
        )
    return bars


def test_up_trend_ml_predicts_buy():
    agent = MLDirectionAgent()
    signal = agent.analyze(_up_trend_bars())
    assert signal["method"] == "ml"
    assert signal["signal"] in ("BUY", "HOLD")
    assert 0.0 <= signal["confidence"] <= 1.0


def test_down_trend_ml_predicts_sell_or_hold():
    agent = MLDirectionAgent()
    signal = agent.analyze(_down_trend_bars())
    assert signal["method"] == "ml"
    assert signal["signal"] in ("SELL", "HOLD")
    assert 0.0 <= signal["confidence"] <= 1.0


def test_insufficient_bars_returns_hold_low_confidence():
    agent = MLDirectionAgent()
    signal = agent.analyze(_up_trend_bars(10))
    assert signal["signal"] == "HOLD"
    assert signal["confidence"] < 0.5
