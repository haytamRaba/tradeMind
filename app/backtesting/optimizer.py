"""Grid-search parameter optimization for the deterministic strategies."""

from __future__ import annotations

from typing import Any, Iterable

import pandas as pd

from app.analysis.indicators import calculate_indicator_series
from app.backtesting.engine import (
    BacktestConfig,
    BacktestResult,
    prepare_frame,
    simulate_signals,
)
from app.strategies.base import TradeSignal


def optimize_strategy(
    bars: list[dict[str, Any]],
    *,
    method: str = "moving_average",
    config: BacktestConfig | None = None,
    top_n: int = 10,
    fast_windows: Iterable[int] = (5, 10, 15, 20, 25, 30),
    slow_windows: Iterable[int] = (30, 40, 50, 60, 80, 100),
    rsi_periods: Iterable[int] = (7, 14, 21),
    oversold_levels: Iterable[float] = (20, 25, 30, 35),
    overbought_levels: Iterable[float] = (65, 70, 75, 80),
) -> dict[str, Any]:
    """Evaluate a parameter grid and return the best combinations.

    Two parameter families are supported:

    * ``moving_average`` -- fast/slow simple-moving-average crossovers.
    * ``rsi`` -- RSI period and oversold/overbought thresholds.

    Results are ranked by total return, with maximum drawdown reported so a
    high-return/high-risk combination is visible rather than hidden.
    """
    frame = prepare_frame(bars)
    atr_values = calculate_indicator_series(frame)["atr_14"].tolist()
    config = config or BacktestConfig()
    candidates: list[dict[str, Any]] = []

    if method == "moving_average":
        close = frame["close"]
        for fast in sorted({int(value) for value in fast_windows}):
            for slow in sorted({int(value) for value in slow_windows}):
                if fast >= slow or fast < 2 or slow < 3:
                    continue
                fast_ma = close.rolling(fast, min_periods=fast).mean()
                slow_ma = close.rolling(slow, min_periods=slow).mean()
                signals = _ma_signals(close, fast_ma, slow_ma)
                result = simulate_signals(
                    frame,
                    signals,
                    atr_values,
                    strategy=f"ma_{fast}_{slow}",
                    config=config,
                )
                candidates.append(
                    {
                        "parameters": {"fast_window": fast, "slow_window": slow},
                        **_ranking_fields(result),
                    }
                )
    elif method == "rsi":
        close = frame["close"]
        for period in sorted({int(value) for value in rsi_periods}):
            rsi = _rsi(close, period)
            for oversold in sorted({float(value) for value in oversold_levels}):
                for overbought in sorted({float(value) for value in overbought_levels}):
                    if oversold >= overbought:
                        continue
                    signals = _rsi_signals(rsi, oversold, overbought)
                    result = simulate_signals(
                        frame,
                        signals,
                        atr_values,
                        strategy=f"rsi_{period}_{oversold:g}_{overbought:g}",
                        config=config,
                    )
                    candidates.append(
                        {
                            "parameters": {
                                "rsi_period": period,
                                "oversold": oversold,
                                "overbought": overbought,
                            },
                            **_ranking_fields(result),
                        }
                    )
    else:
        raise ValueError("method must be 'moving_average' or 'rsi'")

    ranked = sorted(
        candidates,
        key=lambda item: (item["total_return_pct"], item["max_drawdown_pct"]),
        reverse=True,
    )
    return {
        "method": method,
        "evaluated": len(candidates),
        "best": ranked[0] if ranked else None,
        "results": ranked[: max(1, top_n)],
    }


def _ma_signals(
    close: pd.Series, fast_ma: pd.Series, slow_ma: pd.Series
) -> list[TradeSignal]:
    signals: list[TradeSignal] = []
    for index in range(len(close)):
        fast = fast_ma.iloc[index]
        slow = slow_ma.iloc[index]
        price = close.iloc[index]
        if pd.isna(fast) or pd.isna(slow):
            signals.append(TradeSignal.INSUFFICIENT_DATA)
        elif fast > slow and price > fast:
            signals.append(TradeSignal.BUY)
        elif fast < slow and price < fast:
            signals.append(TradeSignal.SELL)
        else:
            signals.append(TradeSignal.HOLD)
    return signals


def _rsi_signals(
    rsi: pd.Series, oversold: float, overbought: float
) -> list[TradeSignal]:
    signals: list[TradeSignal] = []
    for value in rsi:
        if pd.isna(value):
            signals.append(TradeSignal.INSUFFICIENT_DATA)
        elif value <= oversold:
            signals.append(TradeSignal.BUY)
        elif value >= overbought:
            signals.append(TradeSignal.SELL)
        else:
            signals.append(TradeSignal.HOLD)
    return signals


def _rsi(close: pd.Series, period: int) -> pd.Series:
    changes = close.diff()
    gains = changes.clip(lower=0)
    losses = -changes.clip(upper=0)
    average_gain = gains.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    average_loss = losses.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    relative_strength = average_gain / average_loss.replace(0, float("nan"))
    rsi = 100 - (100 / (1 + relative_strength))
    rsi = rsi.mask((average_loss == 0) & (average_gain > 0), 100)
    return rsi.mask((average_loss == 0) & (average_gain == 0), 50)


def _ranking_fields(result: BacktestResult) -> dict[str, Any]:
    return {
        "total_return_pct": result.total_return_pct,
        "annualized_return_pct": result.annualized_return_pct,
        "max_drawdown_pct": result.max_drawdown_pct,
        "sharpe_ratio": result.sharpe_ratio,
        "win_rate_pct": result.win_rate_pct,
        "profit_factor": result.profit_factor,
        "total_trades": result.total_trades,
    }
