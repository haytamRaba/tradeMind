"""Correlation analysis used by the paper-trading risk guard."""

from __future__ import annotations

from typing import Any, Iterable

import pandas as pd


def close_frame(bars_by_ticker: dict[str, list[dict[str, Any]]]) -> pd.DataFrame:
    """Build an aligned close-price frame from stored OHLCV bars."""
    series: dict[str, pd.Series] = {}
    for ticker, bars in bars_by_ticker.items():
        if not bars:
            continue
        frame = pd.DataFrame(bars)
        if "timestamp" not in frame.columns or "close" not in frame.columns:
            continue
        index = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce")
        values = pd.to_numeric(frame["close"], errors="coerce")
        clean = pd.Series(values.to_numpy(), index=index).dropna()
        clean = clean[~clean.index.isna()].sort_index()
        if not clean.empty:
            series[ticker.upper()] = clean
    if not series:
        return pd.DataFrame()
    return pd.DataFrame(series).sort_index()


def correlation_matrix(
    bars_by_ticker: dict[str, list[dict[str, Any]]],
    *,
    window: int = 60,
    min_observations: int = 20,
) -> dict[str, dict[str, float | None]]:
    """Return a Pearson correlation matrix of daily returns.

    Tickers without enough overlapping observations are still present in the
    result; their unavailable pairs are ``None`` rather than fabricated zeros.
    """
    closes = close_frame(bars_by_ticker)
    if closes.empty:
        return {}
    returns = closes.pct_change(fill_method=None)
    if window > 0:
        returns = returns.tail(window)
    matrix = returns.corr(min_periods=min_observations)
    result: dict[str, dict[str, float | None]] = {}
    for ticker in matrix.columns:
        row: dict[str, float | None] = {}
        for other in matrix.columns:
            value = matrix.loc[ticker, other]
            row[other] = None if pd.isna(value) else round(float(value), 4)
        result[str(ticker)] = row
    return result


def max_pairwise_correlation(
    candidate: str,
    existing: Iterable[str],
    bars_by_ticker: dict[str, list[dict[str, Any]]],
    *,
    threshold: float,
    window: int = 60,
    min_observations: int = 20,
) -> dict[str, Any] | None:
    """Return the strongest offending pair, or ``None`` when the trade is safe."""
    candidate = candidate.upper()
    existing_symbols = [symbol.upper() for symbol in existing if symbol.upper() != candidate]
    if not existing_symbols:
        return None
    matrix = correlation_matrix(
        bars_by_ticker, window=window, min_observations=min_observations
    )
    candidate_row = matrix.get(candidate, {})
    worst: dict[str, Any] | None = None
    for symbol in existing_symbols:
        value = candidate_row.get(symbol)
        if value is None:
            continue
        if abs(value) >= threshold and (
            worst is None or abs(value) > abs(worst["correlation"])
        ):
            worst = {"ticker": symbol, "correlation": value, "threshold": threshold}
    return worst
