"""Risk-parity weights and rebalance planning for paper portfolios."""

from __future__ import annotations

from math import floor, sqrt
from typing import Any, Iterable

import pandas as pd


def annualized_volatility(
    bars: list[dict[str, Any]], *, window: int = 20
) -> float | None:
    """Return the trailing annualized volatility of a ticker, if available."""
    if not bars:
        return None
    frame = pd.DataFrame(bars)
    if "close" not in frame.columns or "timestamp" not in frame.columns:
        return None
    close = pd.Series(
        pd.to_numeric(frame["close"], errors="coerce").to_numpy(),
        index=pd.to_datetime(frame["timestamp"], utc=True, errors="coerce"),
    ).dropna()
    returns = close.pct_change(fill_method=None).tail(window)
    if len(returns.dropna()) < max(5, window // 2):
        return None
    volatility = float(returns.std(ddof=1) * sqrt(252))
    if not pd.notna(volatility) or volatility <= 0:
        return None
    return volatility


def risk_parity_weights(
    bars_by_ticker: dict[str, list[dict[str, Any]]], *, window: int = 20
) -> dict[str, float]:
    """Allocate inversely to trailing volatility.

    Tickers with insufficient history share the weight equally with the rest
    of the usable universe.  The result always sums to 1.0 when non-empty.
    """
    tickers = [ticker.upper() for ticker in bars_by_ticker]
    if not tickers:
        return {}
    volatilities = {
        ticker: annualized_volatility(bars_by_ticker.get(ticker, []), window=window)
        for ticker in tickers
    }
    usable = {ticker: vol for ticker, vol in volatilities.items() if vol is not None}
    if not usable:
        return equal_weights(tickers)
    # Tickers with too little history receive the median volatility of the
    # usable universe instead of being silently dropped from the portfolio.
    missing = [ticker for ticker in tickers if ticker not in usable]
    if missing:
        fallback = sorted(usable.values())[len(usable) // 2]
        usable.update({ticker: fallback for ticker in missing})
    inverse = {ticker: 1.0 / vol for ticker, vol in usable.items()}
    total = sum(inverse.values())
    return {
        ticker: round(value / total, 6) for ticker, value in inverse.items()
    }


def equal_weights(tickers: Iterable[str]) -> dict[str, float]:
    """Return an equal-weight allocation for the supplied symbols."""
    unique = list(dict.fromkeys(ticker.upper() for ticker in tickers if ticker))
    if not unique:
        return {}
    weight = 1.0 / len(unique)
    return {ticker: round(weight, 6) for ticker in unique}


def rebalance_plan(
    *,
    positions: list[dict[str, Any]],
    target_weights: dict[str, float],
    latest_prices: dict[str, float],
    equity: float,
) -> list[dict[str, Any]]:
    """Translate target weights into whole-share paper orders.

    The plan is informational; the API can optionally execute it through the
    paper broker.  Sells are capped at the existing position size.
    """
    if equity <= 0:
        return []
    position_map = {
        position["ticker"].upper(): position for position in positions
    }
    tickers = list(
        dict.fromkeys(
            [*target_weights.keys(), *position_map.keys()]
        )
    )
    plan: list[dict[str, Any]] = []
    for ticker in tickers:
        ticker = ticker.upper()
        price = latest_prices.get(ticker)
        if price is None or price <= 0:
            continue
        position = position_map.get(ticker)
        current_value = float(position["market_value"]) if position else 0.0
        current_quantity = int(float(position["quantity"])) if position else 0
        target_weight = float(target_weights.get(ticker, 0.0))
        target_value = equity * target_weight
        delta = target_value - current_value
        quantity = floor(abs(delta) / price)
        if quantity <= 0:
            continue
        if delta > 0:
            plan.append(
                {
                    "ticker": ticker,
                    "side": "BUY",
                    "quantity": quantity,
                    "price": round(price, 4),
                    "current_value": round(current_value, 2),
                    "target_value": round(target_value, 2),
                    "target_weight": round(target_weight, 6),
                    "estimated_value": round(quantity * price, 2),
                }
            )
        else:
            quantity = min(quantity, current_quantity)
            if quantity <= 0:
                continue
            plan.append(
                {
                    "ticker": ticker,
                    "side": "SELL",
                    "quantity": quantity,
                    "price": round(price, 4),
                    "current_value": round(current_value, 2),
                    "target_value": round(target_value, 2),
                    "target_weight": round(target_weight, 6),
                    "estimated_value": round(quantity * price, 2),
                }
            )
    return plan
