"""Streamlit caching wrappers for API calls."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import streamlit as st

from frontend.services.async_runner import run_async

_PORTFOLIO_NUMERIC_FIELDS = (
    "starting_cash",
    "cash",
    "equity",
    "market_exposure",
    "unrealized_pnl",
    "realized_pnl_today",
)

_POSITION_NUMERIC_FIELDS = (
    "quantity",
    "average_entry_price",
    "stop_loss",
    "take_profit",
    "latest_price",
    "market_value",
    "unrealized_pnl",
)

_ORDER_NUMERIC_FIELDS = (
    "quantity",
    "execution_price",
    "stop_loss",
    "take_profit",
    "realized_pnl",
    "cash_after",
)

FALLBACK_SYMBOLS = (
    "AAPL",
    "MSFT",
    "NVDA",
    "AMZN",
    "GOOGL",
    "META",
    "TSLA",
    "SPY",
    "QQQ",
    "JPM",
    "XOM",
    "NEE",
)


def _to_float(value: Any, default: float = 0.0) -> float:
    """Convert a JSON-decoded value (Decimal / str / int / float / None) to float.

    The FastAPI backend serializes ``Decimal`` fields as JSON strings, so the
    frontend must coerce them back to numbers before formatting/comparing them.
    """
    if value is None:
        return default
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float, Decimal)):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clean_numeric(obj: dict, fields: tuple[str, ...]) -> dict:
    """Return a copy of ``obj`` with the given numeric fields coerced to float."""
    cleaned = dict(obj)
    for field in fields:
        if field in cleaned:
            cleaned[field] = _to_float(cleaned.get(field))
    return cleaned


@st.cache_data(ttl=60)
def cached_market_data(ticker: str, period: str, interval: str) -> dict:
    """Cache market data fetch."""
    return run_async(lambda c: c.get_market_data(ticker, period, interval))


@st.cache_data(ttl=3600)
def cached_symbols() -> list[dict]:
    """Return the saved ticker catalog, with an offline fallback list.

    The API seeds the bundled catalog on first use and also includes every
    symbol that has ever been fetched from the market-data provider.
    """
    try:
        payload = run_async(lambda c: c.get_symbols(limit=1000)) or {}
        symbols = payload.get("symbols", [])
        if symbols:
            return symbols
    except Exception:
        pass
    return [
        {"symbol": symbol, "name": symbol, "exchange": "UNKNOWN", "sector": "UNKNOWN"}
        for symbol in FALLBACK_SYMBOLS
    ]


@st.cache_data(ttl=300)
def cached_backtest(
    ticker: str,
    period: str,
    interval: str,
    strategy: str,
    initial_cash: float,
    risk_per_trade: float = 0.01,
    max_position_pct: float = 0.10,
) -> dict:
    """Cache a strategy backtest result."""
    return run_async(
        lambda c: c.run_backtest(
            ticker,
            period=period,
            interval=interval,
            strategy=strategy,
            initial_cash=initial_cash,
            risk_per_trade=risk_per_trade,
            max_position_pct=max_position_pct,
        )
    )


@st.cache_data(ttl=300)
def cached_optimization(
    ticker: str, period: str, interval: str, method: str
) -> dict:
    """Cache a parameter-optimization grid search."""
    return run_async(
        lambda c: c.optimize_backtest(
            ticker, period=period, interval=interval, method=method
        )
    )


@st.cache_data(ttl=120)
def cached_alerts(limit: int = 100, acknowledged: bool | None = None) -> list:
    """Cache alert history."""
    return run_async(lambda c: c.get_alerts(limit, acknowledged)) or []


@st.cache_data(ttl=120)
def cached_portfolios() -> list:
    """Cache the list of named paper portfolios."""
    return run_async(lambda c: c.list_portfolios()) or []


@st.cache_data(ttl=120)
def cached_research(ticker: str, period: str, interval: str) -> dict:
    """Cache research agent result."""
    return run_async(lambda c: c.run_research(ticker, period, interval))


@st.cache_data(ttl=30)
def cached_portfolio(portfolio: str = "default") -> dict:
    """Cache portfolio state with numeric fields coerced to float."""
    data = run_async(lambda c: c.get_portfolio(portfolio)) or {}
    data = _clean_numeric(data, _PORTFOLIO_NUMERIC_FIELDS)
    positions = data.get("positions", [])
    if isinstance(positions, list):
        data["positions"] = [
            _clean_numeric(pos, _POSITION_NUMERIC_FIELDS) if isinstance(pos, dict) else pos
            for pos in positions
        ]
    return data


@st.cache_data(ttl=30)
def cached_orders(limit: int = 100, portfolio: str = "default") -> list:
    """Cache order history with numeric fields coerced to float."""
    data = run_async(lambda c: c.get_orders(limit, portfolio)) or []
    if not isinstance(data, list):
        return []
    return [
        _clean_numeric(order, _ORDER_NUMERIC_FIELDS) if isinstance(order, dict) else order
        for order in data
    ]


def clear_all_caches():
    """Clear all cached data."""
    st.cache_data.clear()


def invalidate_market_data():
    """Invalidate market data cache."""
    cached_market_data.clear()


def invalidate_research():
    """Invalidate research cache."""
    cached_research.clear()


def invalidate_symbols():
    """Invalidate the ticker catalog cache."""
    cached_symbols.clear()


def invalidate_portfolio():
    """Invalidate portfolio cache."""
    cached_portfolio.clear()


def invalidate_orders():
    """Invalidate orders cache."""
    cached_orders.clear()


def invalidate_backtests():
    """Invalidate backtest and optimization caches."""
    cached_backtest.clear()
    cached_optimization.clear()


def invalidate_alerts():
    """Invalidate alert history cache."""
    cached_alerts.clear()