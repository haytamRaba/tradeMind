"""Deterministic technical indicators calculated from validated OHLCV bars.

``calculate_indicators`` returns the latest value of every indicator, while
``calculate_indicator_series`` returns the full causal series.  The latter is
used by the backtester so that each bar is evaluated with only the information
available at that bar.
"""

from __future__ import annotations

from math import sqrt
from typing import Any

import numpy as np
import pandas as pd


def calculate_indicator_series(history: pd.DataFrame) -> pd.DataFrame:
    """Return every indicator as a causal series aligned to ``history``."""
    required = {"high", "low", "close"}
    missing = required.difference(history.columns)
    if missing:
        raise ValueError(f"History is missing columns: {', '.join(sorted(missing))}")
    if history.empty:
        return pd.DataFrame(columns=list(_INDICATOR_NAMES))

    close = pd.to_numeric(history["close"], errors="raise").astype(float)
    high = pd.to_numeric(history["high"], errors="raise").astype(float)
    low = pd.to_numeric(history["low"], errors="raise").astype(float)
    sma_20 = close.rolling(20, min_periods=20).mean()
    sma_50 = close.rolling(50, min_periods=50).mean()
    ema_12 = close.ewm(span=12, adjust=False, min_periods=12).mean()
    ema_26 = close.ewm(span=26, adjust=False, min_periods=26).mean()
    macd = ema_12 - ema_26
    macd_signal = macd.ewm(span=9, adjust=False, min_periods=9).mean()

    changes = close.diff()
    gains = changes.clip(lower=0)
    losses = -changes.clip(upper=0)
    average_gain = gains.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    average_loss = losses.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    relative_strength = average_gain / average_loss.replace(0, float("nan"))
    rsi = 100 - (100 / (1 + relative_strength))
    rsi = rsi.mask((average_loss == 0) & (average_gain > 0), 100)
    rsi = rsi.mask((average_loss == 0) & (average_gain == 0), 50)

    true_range = pd.concat(
        [high - low, (high - close.shift()).abs(), (low - close.shift()).abs()],
        axis=1,
    ).max(axis=1)
    atr_14 = true_range.rolling(14, min_periods=14).mean()
    bollinger_mid = sma_20
    bollinger_width = close.rolling(20, min_periods=20).std(ddof=0) * 2
    bollinger_upper = bollinger_mid + bollinger_width
    bollinger_lower = bollinger_mid - bollinger_width
    bollinger_range = (bollinger_upper - bollinger_lower).replace(0, float("nan"))
    bollinger_percent_b = (close - bollinger_lower) / bollinger_range
    daily_returns = close.pct_change(fill_method=None)
    volatility = daily_returns.rolling(20, min_periods=20).std(ddof=1) * sqrt(252)

    volume_sma_20 = pd.Series(np.nan, index=history.index)
    volume_ratio = pd.Series(np.nan, index=history.index)
    vwap_20 = pd.Series(np.nan, index=history.index)
    obv_slope_20 = pd.Series(np.nan, index=history.index)
    if "volume" in history.columns:
        volume = pd.to_numeric(history["volume"], errors="coerce").astype(float)
        volume_sma_20 = volume.rolling(20, min_periods=20).mean()
        volume_ratio = volume / volume_sma_20.replace(0, float("nan"))
        typical_price = (high + low + close) / 3
        rolling_volume = volume.rolling(20, min_periods=20).sum()
        vwap_20 = (
            (typical_price * volume).rolling(20, min_periods=20).sum()
            / rolling_volume.replace(0, float("nan"))
        )
        direction = np.sign(close.diff()).fillna(0)
        obv = (direction * volume).cumsum()
        obv_slope_20 = obv.diff(20)

    return pd.DataFrame(
        {
            "sma_20": sma_20,
            "sma_50": sma_50,
            "ema_12": ema_12,
            "ema_26": ema_26,
            "rsi_14": rsi,
            "macd": macd,
            "macd_signal": macd_signal,
            "bollinger_upper": bollinger_upper,
            "bollinger_lower": bollinger_lower,
            "bollinger_percent_b": bollinger_percent_b,
            "atr_14": atr_14,
            "historical_volatility_20": volatility,
            "volume_sma_20": volume_sma_20,
            "volume_ratio": volume_ratio,
            "vwap_20": vwap_20,
            "obv_slope_20": obv_slope_20,
        },
        index=history.index,
    )


def calculate_indicators(history: pd.DataFrame) -> dict[str, float | None]:
    """Calculate the latest value of every indicator used by the strategies."""
    frame = calculate_indicator_series(history)
    if frame.empty:
        return {name: None for name in _INDICATOR_NAMES}
    return {name: _latest(frame[name]) for name in _INDICATOR_NAMES}


_INDICATOR_NAMES = (
    "sma_20",
    "sma_50",
    "ema_12",
    "ema_26",
    "rsi_14",
    "macd",
    "macd_signal",
    "bollinger_upper",
    "bollinger_lower",
    "bollinger_percent_b",
    "atr_14",
    "historical_volatility_20",
    "volume_sma_20",
    "volume_ratio",
    "vwap_20",
    "obv_slope_20",
)


def _latest(series: pd.Series) -> float | None:
    if series.empty:
        return None
    value: Any = series.iloc[-1]
    if pd.isna(value):
        return None
    return float(value)
