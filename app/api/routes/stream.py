"""WebSocket streams for live market data and paper-portfolio positions.

Each message is produced from a short-lived database session, so a long-lived
socket never holds a SQLAlchemy session open.  Provider calls run in a worker
thread to keep the event loop free.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Callable

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder

from app.config import get_settings
from app.database.session import session_scope
from app.execution.paper_trading import PaperTradingService
from app.market_data.providers.yahoo import YahooFinanceProvider
from app.market_data.service import MarketDataService

logger = logging.getLogger(__name__)

router = APIRouter()

MAX_TICKERS = 25
DEFAULT_INTERVAL_SECONDS = 5.0


@router.websocket("/ws/market-data")
async def market_data_stream(websocket: WebSocket) -> None:
    """Push the newest bar for each requested ticker on an interval.

    Query parameters:
      * ``tickers`` -- comma-separated symbols (required)
      * ``interval_seconds`` -- push cadence, 1-300 seconds (default 5)
    """
    if not _authorized(websocket):
        await websocket.close(code=1008, reason="Unauthorized")
        return
    tickers = _parse_tickers(websocket.query_params.get("tickers"))
    if not tickers:
        await websocket.close(code=1008, reason="At least one ticker is required")
        return
    interval = _parse_interval(websocket.query_params.get("interval_seconds"))

    await _push_loop(
        websocket,
        lambda: _market_snapshot_sync(tickers),
        interval,
    )


@router.websocket("/ws/positions")
async def position_stream(websocket: WebSocket) -> None:
    """Push a portfolio snapshot, optionally monitoring protective levels."""
    if not _authorized(websocket):
        await websocket.close(code=1008, reason="Unauthorized")
        return
    portfolio = (websocket.query_params.get("portfolio") or "default").strip().lower()
    monitor = _parse_bool(websocket.query_params.get("monitor"), default=False)
    interval = _parse_interval(websocket.query_params.get("interval_seconds"), default=10.0)

    await _push_loop(
        websocket,
        lambda: _position_snapshot_sync(portfolio, monitor),
        interval,
    )


async def _push_loop(
    websocket: WebSocket,
    producer: Callable[[], dict[str, Any]],
    interval: float,
) -> None:
    await websocket.accept()
    try:
        while True:
            try:
                payload = await asyncio.to_thread(producer)
            except Exception as exc:  # keep the stream alive after one bad tick
                logger.warning("WebSocket producer failed: %s", exc)
                payload = {
                    "type": "error",
                    "sent_at": datetime.now(timezone.utc).isoformat(),
                    "message": str(exc),
                }
            await websocket.send_json(jsonable_encoder(payload))
            await asyncio.sleep(interval)
    except (WebSocketDisconnect, RuntimeError):
        return


def _market_snapshot_sync(tickers: list[str]) -> dict[str, Any]:
    bars: list[dict[str, Any]] = []
    with session_scope() as session:
        service = MarketDataService(provider=YahooFinanceProvider(), session=session)
        for ticker in tickers:
            try:
                result = service.fetch_latest_and_store(ticker)
                bar = result["data"][-1]
                bars.append(
                    {
                        "ticker": result["ticker"],
                        "timestamp": bar["timestamp"],
                        "open": bar["open"],
                        "high": bar["high"],
                        "low": bar["low"],
                        "close": bar["close"],
                        "volume": bar["volume"],
                        "error": None,
                    }
                )
            except Exception as exc:
                bars.append({"ticker": ticker, "error": str(exc)})
    return {
        "type": "market_data",
        "sent_at": datetime.now(timezone.utc).isoformat(),
        "bars": bars,
    }


def _position_snapshot_sync(portfolio: str, monitor: bool) -> dict[str, Any]:
    with session_scope() as session:
        service = PaperTradingService(session)
        exits = (
            service.monitor_protective_levels(portfolio=portfolio) if monitor else []
        )
        snapshot = service.get_portfolio(portfolio)
    return {
        "type": "positions",
        "sent_at": datetime.now(timezone.utc).isoformat(),
        "portfolio": snapshot,
        "exits": exits,
    }


def _parse_tickers(raw: str | None) -> list[str]:
    if not raw:
        return []
    symbols: list[str] = []
    for part in raw.split(","):
        symbol = part.strip().upper()
        if not symbol or symbol in symbols:
            continue
        if len(symbol) > 12 or any(not (character.isalnum() or character in ".-^=") for character in symbol):
            continue
        symbols.append(symbol)
        if len(symbols) >= MAX_TICKERS:
            break
    return symbols


def _parse_interval(raw: str | None, *, default: float = DEFAULT_INTERVAL_SECONDS) -> float:
    if raw is None:
        return default
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return default
    return max(1.0, min(300.0, value))


def _parse_bool(raw: str | None, *, default: bool) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _authorized(websocket: WebSocket) -> bool:
    settings = get_settings()
    if settings.api_key is None:
        return True
    expected = settings.api_key.get_secret_value()
    supplied = websocket.query_params.get("api_key") or websocket.headers.get("x-api-key")
    return supplied == expected
