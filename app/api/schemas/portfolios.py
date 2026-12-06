"""Schemas for multi-portfolio management and allocation endpoints."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class PortfolioSummary(BaseModel):
    name: str
    starting_cash: float
    cash: float
    equity: float
    market_exposure: float
    positions: int


class PortfolioCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=48)
    starting_cash: float | None = Field(default=None, gt=0)


class CorrelationResponse(BaseModel):
    tickers: list[str]
    matrix: dict[str, dict[str, float | None]]


class RiskParityResponse(BaseModel):
    tickers: list[str]
    window: int
    weights: dict[str, float]


class RebalanceRequest(BaseModel):
    tickers: list[str] = Field(default_factory=list)
    method: Literal["equal", "risk_parity", "custom"] = "equal"
    target_weights: dict[str, float] | None = None
    period: str = "6mo"
    interval: str = "1d"
    execute: bool = False

    @field_validator("tickers")
    @classmethod
    def _normalize_tickers(cls, value: list[str]) -> list[str]:
        return [ticker.strip().upper() for ticker in value if ticker.strip()]

    @field_validator("target_weights")
    @classmethod
    def _normalize_weights(
        cls, value: dict[str, float] | None
    ) -> dict[str, float] | None:
        if value is None:
            return None
        return {ticker.upper(): weight for ticker, weight in value.items()}


class RebalanceResponse(BaseModel):
    portfolio: str
    method: str
    equity: float
    weights: dict[str, float]
    plan: list[dict[str, Any]]
    executed: list[dict[str, Any]] = Field(default_factory=list)
