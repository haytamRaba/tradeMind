"""Request and response schemas for auto-trading."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class AutoTraderConfig(BaseModel):
    watchlist: list[str] = Field(default_factory=lambda: ["MSFT", "AAPL", "NVDA"])
    dry_run: bool = True
    kill_switch: bool = False
    max_daily_trades: int = Field(default=5, ge=1)
    cooldown_minutes: int = Field(default=60, ge=0)
    max_positions: int = Field(default=10, ge=1)


class AutoTraderStatusResponse(BaseModel):
    enabled: bool
    kill_switch: bool
    dry_run: bool
    watchlist: list[str]
    daily_trade_count: int
    max_daily_trades: int
    cooldown_minutes: int = 60
    max_positions: int


class AutoTraderToggleRequest(BaseModel):
    enabled: bool


class AutoTraderKillSwitchRequest(BaseModel):
    on: bool


class AutoTraderDecisionResponse(BaseModel):
    ticker: str
    action: str
    confidence: float
    reason: str
    signal: str
    score: float
    dry_run: bool
    executed: bool
    order_id: int | None = None


class AutoTraderRunCycleResponse(BaseModel):
    decisions: list[AutoTraderDecisionResponse]
