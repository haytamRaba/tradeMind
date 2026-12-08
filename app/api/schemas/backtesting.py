"""Response schemas for strategy backtests and optimization."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class BacktestTradeResponse(BaseModel):
    entry_time: str
    exit_time: str
    entry_price: float
    exit_price: float
    quantity: int
    pnl: float
    return_pct: float
    exit_reason: str


class EquityPointResponse(BaseModel):
    timestamp: str
    equity: float
    cash: float
    position_value: float
    drawdown_pct: float


class BacktestResponse(BaseModel):
    ticker: str
    period: str
    interval: str
    strategy: str
    initial_cash: float
    final_equity: float
    total_return_pct: float
    annualized_return_pct: float
    buy_and_hold_return_pct: float
    max_drawdown_pct: float
    sharpe_ratio: float | None = None
    win_rate_pct: float
    profit_factor: float | None = None
    total_trades: int
    wins: int
    losses: int
    average_trade_return_pct: float
    exposure_pct: float
    trades: list[BacktestTradeResponse]
    equity_curve: list[EquityPointResponse]


class OptimizationCandidate(BaseModel):
    model_config = ConfigDict(extra="allow")

    parameters: dict[str, Any]
    total_return_pct: float
    annualized_return_pct: float
    max_drawdown_pct: float
    sharpe_ratio: float | None = None
    win_rate_pct: float
    profit_factor: float | None = None
    total_trades: int


class OptimizationResponse(BaseModel):
    ticker: str
    method: str
    evaluated: int = Field(ge=0)
    best: OptimizationCandidate | None = None
    results: list[OptimizationCandidate]
