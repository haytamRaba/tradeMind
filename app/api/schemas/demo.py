"""Contracts for the isolated MAD-denominated paper-trading demo."""

from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


class DemoPolicy(BaseModel):
    starting_balance_mad: float = Field(default=10_000, gt=0, le=100_000_000)
    risk_per_trade_pct: float = Field(default=0.01, gt=0, le=0.05)
    max_position_pct: float = Field(default=0.10, gt=0, le=0.50)
    max_portfolio_exposure_pct: float = Field(default=0.50, gt=0, le=0.90)
    max_daily_loss_pct: float = Field(default=0.03, gt=0, le=0.20)
    max_open_positions: int = Field(default=5, ge=1, le=20)
    max_trades_per_day: int = Field(default=10, ge=1, le=100)
    cooldown_minutes: int = Field(default=15, ge=0, le=1440)
    max_holding_days: int = Field(default=20, ge=1, le=365)
    research_period: Literal["1mo", "3mo", "6mo", "1y"] = "6mo"


class DemoInitializeRequest(BaseModel):
    policy: DemoPolicy = Field(default_factory=DemoPolicy)


class DemoAgentRequest(BaseModel):
    ticker: str = Field(min_length=1, max_length=12)
    request: str = Field(min_length=1, max_length=1000)
    request_id: str = Field(default_factory=lambda: uuid4().hex, min_length=8, max_length=64)
    mode: Literal["teacher", "automatic"] = "teacher"
    active: bool = False
    validated: bool = False
    strategy_profile: Literal["consensus", "trend", "reversion"] = "consensus"
    agent_role: Literal["research", "teacher", "trading"] = "teacher"
    expected_signal: Literal["BUY", "SELL"] | None = None
    reference_price_usd: float | None = Field(default=None, gt=0)
    policy: DemoPolicy = Field(default_factory=DemoPolicy)

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        ticker = value.strip().upper()
        if not ticker or any(char.isspace() for char in ticker):
            raise ValueError("A valid ticker symbol is required")
        return ticker

    @field_validator("request")
    @classmethod
    def trim_request(cls, value: str) -> str:
        request = value.strip()
        if not request:
            raise ValueError("Describe what you want the demo agent to analyze")
        return request


class DemoPosition(BaseModel):
    ticker: str
    quantity: float
    average_entry_price: float
    latest_price: float
    market_value: float
    unrealized_pnl: float
    stop_loss: float
    take_profit: float | None = None


class DemoAccountResponse(BaseModel):
    account_id: str
    portfolio: str
    currency: Literal["MAD"] = "MAD"
    starting_balance: float
    cash: float
    equity: float
    market_exposure: float
    realized_pnl_today: float
    positions: list[DemoPosition]
    usd_mad_rate: float | None = None


class DemoProcessResponse(BaseModel):
    account_id: str
    ticker: str
    mode: Literal["teacher", "automatic"]
    signal: str
    price_usd: float
    price_mad: float
    usd_mad_rate: float
    quote_currency: str = "USD"
    quote_to_mad_rate: float = 1
    rationale: str
    analysis: dict
    review: dict
    execution: dict | None = None


class DemoMonitorRequest(BaseModel):
    mode: Literal["teacher", "automatic"] = "teacher"
    active: bool = False
    validated: bool = False
    policy: DemoPolicy = Field(default_factory=DemoPolicy)


class DemoMonitorResponse(BaseModel):
    account_id: str
    checked: list[str]
    errors: list[dict[str, str]]
    exits: list[dict]
