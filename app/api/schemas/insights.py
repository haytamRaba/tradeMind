"""Request/response schemas for rationale, debate, news, and fundamentals."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class NewsSentimentRequest(BaseModel):
    ticker: str = Field(min_length=1, max_length=12)
    headlines: list[str] = Field(default_factory=list, max_length=100)
    limit: int = Field(default=20, ge=1, le=100)

    @field_validator("ticker")
    @classmethod
    def _normalize_ticker(cls, value: str) -> str:
        symbol = value.strip().upper()
        if not symbol or any(character.isspace() for character in symbol):
            raise ValueError("A valid ticker symbol is required")
        return symbol


class DeepResearchResponse(BaseModel):
    report: dict[str, Any]
    rationale: dict[str, Any]
    debate: dict[str, Any]
    news_sentiment: dict[str, Any] | None = None
    fundamentals: dict[str, Any] | None = None
    errors: list[dict[str, str]] = Field(default_factory=list)


class PreTradeRequest(BaseModel):
    horizon: Literal["short", "medium", "long"] = "medium"
    risk_profile: Literal["conservative", "balanced", "aggressive"] = "balanced"
    objective: Literal["growth", "income", "capital_preservation"] = "growth"
    focus: Literal["technical", "fundamental", "news", "risk", "all"] = "all"
    question: str = Field(default="", max_length=500)


class RetrievedEvidence(BaseModel):
    source: str
    category: str
    content: str


class PreTradeResponse(BaseModel):
    ticker: str
    signal: str
    summary: str
    considerations: list[str]
    parameters: PreTradeRequest
    evidence: list[RetrievedEvidence]
    generated_at: str
    source: Literal["retrieval", "openai"] = "retrieval"
