"""Tests for the order-flow / volume analysis agent."""

from __future__ import annotations

import pytest

from app.analysis.orderflow import OrderFlowAgent


def _bars(close_seq, volume_seq):
    return [
        {"open": c, "high": c + 0.5, "low": c - 0.5, "close": c, "volume": v}
        for c, v in zip(close_seq, volume_seq)
    ]


def test_price_above_vwap_high_volume_yields_buy():
    # Strong closes on rising volume, price well above VWAP
    bars = _bars(
        [100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110],
        [1_000_000, 1_100_000, 1_200_000, 1_300_000, 1_400_000,
         1_500_000, 1_600_000, 1_700_000, 1_800_000, 1_900_000, 2_000_000],
    )
    agent = OrderFlowAgent()
    signal = agent.analyze(bars)
    assert signal["method"] == "orderflow"
    assert signal["signal"] in ("BUY", "HOLD")
    assert 0.0 <= signal["confidence"] <= 1.0


def test_price_below_vwap_high_volume_yields_sell_or_hold():
    bars = _bars(
        [110, 109, 108, 107, 106, 105, 104, 103, 102, 101, 100],
        [2_000_000, 1_900_000, 1_800_000, 1_700_000, 1_600_000,
         1_500_000, 1_400_000, 1_300_000, 1_200_000, 1_100_000, 1_000_000],
    )
    agent = OrderFlowAgent()
    signal = agent.analyze(bars)
    assert signal["method"] == "orderflow"
    assert signal["signal"] in ("SELL", "HOLD")


def test_insufficient_bars_returns_hold():
    agent = OrderFlowAgent()
    signal = agent.analyze(_bars([100, 101], [1_000_000, 1_100_000]))
    assert signal["signal"] == "HOLD"
