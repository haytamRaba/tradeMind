"""Causal indicator tests and strategy-registry checks."""

import numpy as np
import pandas as pd
import pytest

from app.analysis.indicators import (
    calculate_indicator_series,
    calculate_indicators,
)
from app.strategies.base import TradeSignal
from app.strategies.bollinger_bands import BollingerBandsStrategy
from app.strategies.strategy_engine import STRATEGY_REGISTRY, StrategyEngine
from app.strategies.volume_weighted import VolumeWeightedStrategy


def make_history(count: int = 140) -> pd.DataFrame:
    index = pd.date_range("2024-01-01", periods=count, freq="D", tz="UTC")
    close = np.linspace(100.0, 180.0, count) + np.sin(np.arange(count) / 3) * 2
    return pd.DataFrame(
        {
            "open": close - 0.5,
            "high": close + 1.5,
            "low": close - 1.5,
            "close": close,
            "volume": np.linspace(100_000, 300_000, count),
        },
        index=index,
    )


def test_indicator_series_is_causal_for_every_window():
    history = make_history()
    full = calculate_indicator_series(history)
    partial = calculate_indicator_series(history.iloc[:90])

    for column in (
        "sma_20",
        "sma_50",
        "rsi_14",
        "macd",
        "macd_signal",
        "bollinger_percent_b",
        "atr_14",
        "historical_volatility_20",
        "volume_ratio",
        "vwap_20",
        "obv_slope_20",
    ):
        expected = full[column].iloc[89]
        actual = partial[column].iloc[-1]
        if pd.isna(expected):
            assert pd.isna(actual)
        else:
            assert actual == pytest.approx(expected)


def test_latest_indicators_match_the_series():
    history = make_history()
    series = calculate_indicator_series(history)
    latest = calculate_indicators(history)

    assert set(latest) == set(series.columns)
    for column, value in latest.items():
        raw = series[column].iloc[-1]
        if pd.isna(raw):
            assert value is None
        else:
            assert value == pytest.approx(float(raw))


def test_registry_contains_the_six_deterministic_strategies():
    assert set(STRATEGY_REGISTRY) == {
        "moving_average_crossover",
        "rsi_mean_reversion",
        "macd_momentum",
        "trend_following",
        "bollinger_bands",
        "volume_weighted",
    }
    indicators = calculate_indicators(make_history())
    for name, strategy_class in STRATEGY_REGISTRY.items():
        result = strategy_class().evaluate(180.0, indicators)
        assert result.strategy == name
        assert isinstance(result.signal, TradeSignal)


def test_consensus_engine_uses_votes_and_never_invents_confidence():
    decision = StrategyEngine().evaluate(180.0, calculate_indicators(make_history()))

    assert len(decision.strategies) == 6
    assert decision.buy_votes + decision.sell_votes + decision.hold_votes <= 6
    assert decision.signal in {
        TradeSignal.BUY,
        TradeSignal.SELL,
        TradeSignal.HOLD,
        TradeSignal.INSUFFICIENT_DATA,
    }
    if decision.signal == TradeSignal.BUY:
        assert decision.buy_votes >= 2 and decision.buy_votes > decision.sell_votes
    if decision.signal == TradeSignal.SELL:
        assert decision.sell_votes >= 2 and decision.sell_votes > decision.buy_votes


def test_bollinger_bands_react_to_band_breaks():
    strategy = BollingerBandsStrategy()
    base = {
        "bollinger_upper": 110.0,
        "bollinger_lower": 90.0,
        "bollinger_percent_b": 0.5,
    }

    assert strategy.evaluate(89.0, base).signal == TradeSignal.BUY
    assert strategy.evaluate(111.0, base).signal == TradeSignal.SELL
    assert strategy.evaluate(100.0, base).signal == TradeSignal.HOLD
    assert strategy.evaluate(100.0, {}).signal == TradeSignal.INSUFFICIENT_DATA


def test_volume_weighted_requires_price_volume_and_obv_agreement():
    strategy = VolumeWeightedStrategy()
    bullish = {"vwap_20": 100.0, "volume_ratio": 1.5, "obv_slope_20": 1_000.0}
    bearish = {"vwap_20": 100.0, "volume_ratio": 1.5, "obv_slope_20": -1_000.0}
    quiet = {"vwap_20": 100.0, "volume_ratio": 0.6, "obv_slope_20": 1_000.0}

    assert strategy.evaluate(101.0, bullish).signal == TradeSignal.BUY
    assert strategy.evaluate(99.0, bearish).signal == TradeSignal.SELL
    assert strategy.evaluate(101.0, quiet).signal == TradeSignal.HOLD
    assert strategy.evaluate(101.0, {}).signal == TradeSignal.INSUFFICIENT_DATA
