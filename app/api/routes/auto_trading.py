"""Auto-trading control and execution endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from app.api.dependencies import get_auto_trader, persist_auto_trader_config
from app.api.schemas.auto_trading import (
    AutoTraderConfig,
    AutoTraderDecisionResponse,
    AutoTraderKillSwitchRequest,
    AutoTraderRunCycleResponse,
    AutoTraderStatusResponse,
    AutoTraderToggleRequest,
)
from app.auto_trading.auto_trader import AutoTrader

router = APIRouter(prefix="/auto-trading", tags=["auto-trading"])


@router.get("/status", response_model=AutoTraderStatusResponse, tags=["auto-trading"])
def auto_trading_status(
    trader: AutoTrader = Depends(get_auto_trader),
) -> AutoTraderStatusResponse:
    """Current auto-trading configuration and guard state."""
    status = trader.status()
    return AutoTraderStatusResponse(**status)


@router.post("/enable", response_model=AutoTraderStatusResponse, tags=["auto-trading"])
def auto_trading_enable(
    trader: AutoTrader = Depends(get_auto_trader),
) -> AutoTraderStatusResponse:
    """Enable automatic execution."""
    trader.enable()
    persist_auto_trader_config(trader)
    return AutoTraderStatusResponse(**trader.status())


@router.post("/disable", response_model=AutoTraderStatusResponse, tags=["auto-trading"])
def auto_trading_disable(
    trader: AutoTrader = Depends(get_auto_trader),
) -> AutoTraderStatusResponse:
    """Disable automatic execution."""
    trader.disable()
    persist_auto_trader_config(trader)
    return AutoTraderStatusResponse(**trader.status())


@router.post("/kill-switch", response_model=AutoTraderStatusResponse, tags=["auto-trading"])
def auto_trading_kill_switch(
    request: AutoTraderKillSwitchRequest,
    trader: AutoTrader = Depends(get_auto_trader),
) -> AutoTraderStatusResponse:
    """Turn the kill switch on or off (blocks all trades when on)."""
    trader.switch_kill(request.on)
    persist_auto_trader_config(trader)
    return AutoTraderStatusResponse(**trader.status())


@router.post(
    "/configure", response_model=AutoTraderStatusResponse, tags=["auto-trading"]
)
def auto_trading_configure(
    config: AutoTraderConfig,
    trader: AutoTrader = Depends(get_auto_trader),
) -> AutoTraderStatusResponse:
    """Update watchlist and guard limits (dry run, kill switch, limits)."""
    trader.watchlist = [t.strip().upper() for t in config.watchlist]
    trader.dry_run = config.dry_run
    trader.kill_switch = config.kill_switch
    trader.max_daily_trades = config.max_daily_trades
    trader.cooldown_minutes = config.cooldown_minutes
    trader.max_positions = config.max_positions
    persist_auto_trader_config(trader)
    return AutoTraderStatusResponse(**trader.status())


@router.post(
    "/run-cycle", response_model=AutoTraderRunCycleResponse, tags=["auto-trading"]
)
def auto_trading_run_cycle(
    trader: AutoTrader = Depends(get_auto_trader),
) -> AutoTraderRunCycleResponse:
    """Run one analysis + execution cycle across the watchlist."""
    decisions = trader.run_cycle()
    persist_auto_trader_config(trader)
    return AutoTraderRunCycleResponse(
        decisions=[
            AutoTraderDecisionResponse(
                ticker=d.ticker,
                action=d.action,
                confidence=d.confidence,
                reason=d.reason,
                signal=d.signal,
                score=d.score,
                dry_run=d.dry_run,
                executed=d.executed,
                order_id=d.order_id,
            )
            for d in decisions.values()
        ]
    )


@router.get("/decisions", response_model=list[AutoTraderDecisionResponse], tags=["auto-trading"])
def auto_trading_decisions(
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    trader: AutoTrader = Depends(get_auto_trader),
) -> list[AutoTraderDecisionResponse]:
    """Recent auto-trading decisions (in-session audit trail)."""
    items = trader.decisions[-limit:]
    return [
        AutoTraderDecisionResponse(
            ticker=d.ticker,
            action=d.action,
            confidence=d.confidence,
            reason=d.reason,
            signal=d.signal,
            score=d.score,
            dry_run=d.dry_run,
            executed=d.executed,
            order_id=d.order_id,
        )
        for d in items
    ]
