"""Tests for the macro regime analysis agent."""

from __future__ import annotations

from typing import Any

import pytest

from app.analysis.macro import MacroRegimeAgent


@pytest.fixture
def risk_on() -> dict[str, Any]:
    return {"vix": 15.0, "tnx_10y": 3.5, "sp500_change_pct": 1.2, "dxy_change_pct": -0.3}


@pytest.fixture
def risk_off() -> dict[str, Any]:
    return {"vix": 35.0, "tnx_10y": 5.0, "sp500_change_pct": -1.5, "dxy_change_pct": 0.8}


def test_risk_on_regime_yields_buy(risk_on):
    agent = MacroRegimeAgent()
    signal = agent.analyze(risk_on)
    assert signal["signal"] == "BUY"
    assert signal["method"] == "macro"
    assert 0.0 <= signal["confidence"] <= 1.0


def test_risk_off_regime_yields_sell(risk_off):
    agent = MacroRegimeAgent()
    signal = agent.analyze(risk_off)
    assert signal["signal"] == "SELL"


def test_neutral_regime_yields_hold():
    neutral = {"vix": 22.0, "tnx_10y": 4.0, "sp500_change_pct": 0.1, "dxy_change_pct": 0.0}
    agent = MacroRegimeAgent()
    signal = agent.analyze(neutral)
    assert signal["signal"] == "HOLD"


def test_missing_indicators_returns_hold_low_confidence():
    agent = MacroRegimeAgent()
    signal = agent.analyze({})
    assert signal["signal"] == "HOLD"
    assert signal["confidence"] < 0.4
