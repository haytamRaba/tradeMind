"""Deterministic fundamental-analysis agent.

The analyzer consumes a provider payload, scores only the metrics that are
present, and lists the metrics that are missing.  It is intentionally not a
valuation model: it produces an explainable checklist-style rating for the
research dashboard.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

from app.market_data.providers.interfaces import ProviderError

RATING_STRONG_BUY = "STRONG_BUY"
RATING_BUY = "BUY"
RATING_HOLD = "HOLD"
RATING_SELL = "SELL"
RATING_STRONG_SELL = "STRONG_SELL"


class FundamentalReport(BaseModel):
    ticker: str
    generated_at: datetime
    name: str
    sector: str | None = None
    industry: str | None = None
    currency: str | None = None
    market_cap: float | None = None
    current_price: float | None = None
    trailing_pe: float | None = None
    forward_pe: float | None = None
    price_to_book: float | None = None
    profit_margin: float | None = None
    operating_margin: float | None = None
    revenue_growth: float | None = None
    earnings_growth: float | None = None
    debt_to_equity: float | None = None
    return_on_equity: float | None = None
    free_cash_flow: float | None = None
    dividend_yield: float | None = None
    beta: float | None = None
    target_mean_price: float | None = None
    score: int = Field(ge=0, le=100)
    rating: Literal["STRONG_BUY", "BUY", "HOLD", "SELL", "STRONG_SELL"]
    strengths: list[str]
    weaknesses: list[str]
    missing_metrics: list[str]
    limitations: list[str]
    source: Literal["deterministic"] = "deterministic"


class FundamentalsProvider(Protocol):
    def fetch_fundamentals(self, ticker: str | None = None) -> dict[str, Any]: ...


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if result == result else None


def analyze_fundamentals(ticker: str, payload: dict[str, Any]) -> FundamentalReport:
    """Score the available fundamentals and expose missing information."""
    symbol = ticker.strip().upper()
    metrics: dict[str, float | None] = {
        "market_cap": _number(payload.get("market_cap")),
        "current_price": _number(payload.get("current_price")),
        "trailing_pe": _number(payload.get("trailing_pe")),
        "forward_pe": _number(payload.get("forward_pe")),
        "price_to_book": _number(payload.get("price_to_book")),
        "profit_margin": _number(payload.get("profit_margin")),
        "operating_margin": _number(payload.get("operating_margin")),
        "revenue_growth": _number(payload.get("revenue_growth")),
        "earnings_growth": _number(payload.get("earnings_growth")),
        "debt_to_equity": _number(payload.get("debt_to_equity")),
        "return_on_equity": _number(payload.get("return_on_equity")),
        "free_cash_flow": _number(payload.get("free_cash_flow")),
        "dividend_yield": _number(payload.get("dividend_yield")),
        "beta": _number(payload.get("beta")),
        "target_mean_price": _number(payload.get("target_mean_price")),
    }
    score = 50
    strengths: list[str] = []
    weaknesses: list[str] = []

    profit_margin = metrics["profit_margin"]
    if profit_margin is not None:
        if profit_margin >= 0.20:
            score += 12
            strengths.append(f"Net margin is strong at {profit_margin:.1%}.")
        elif profit_margin >= 0.10:
            score += 8
            strengths.append(f"Net margin is healthy at {profit_margin:.1%}.")
        elif profit_margin >= 0:
            score += 4
        else:
            score -= 12
            weaknesses.append(f"Net margin is negative at {profit_margin:.1%}.")

    operating_margin = metrics["operating_margin"]
    if operating_margin is not None:
        if operating_margin >= 0.15:
            score += 6
            strengths.append(f"Operating margin is {operating_margin:.1%}.")
        elif operating_margin >= 0.05:
            score += 3
        else:
            score -= 6
            weaknesses.append(f"Operating margin is thin at {operating_margin:.1%}.")

    roe = metrics["return_on_equity"]
    if roe is not None:
        if roe >= 0.20:
            score += 10
            strengths.append(f"Return on equity is high at {roe:.1%}.")
        elif roe >= 0.10:
            score += 5
        elif roe < 0:
            score -= 8
            weaknesses.append(f"Return on equity is negative at {roe:.1%}.")

    revenue_growth = metrics["revenue_growth"]
    if revenue_growth is not None:
        if revenue_growth >= 0.20:
            score += 10
            strengths.append(f"Revenue growth is strong at {revenue_growth:.1%}.")
        elif revenue_growth >= 0.08:
            score += 6
            strengths.append(f"Revenue growth is {revenue_growth:.1%}.")
        elif revenue_growth < 0:
            score -= 10
            weaknesses.append(f"Revenue is shrinking at {revenue_growth:.1%}.")

    earnings_growth = metrics["earnings_growth"]
    if earnings_growth is not None:
        if earnings_growth >= 0.20:
            score += 8
            strengths.append(f"Earnings growth is strong at {earnings_growth:.1%}.")
        elif earnings_growth >= 0.05:
            score += 4
        elif earnings_growth < 0:
            score -= 8
            weaknesses.append(f"Earnings are declining at {earnings_growth:.1%}.")

    debt_to_equity = metrics["debt_to_equity"]
    if debt_to_equity is not None:
        if debt_to_equity <= 50:
            score += 8
            strengths.append(f"Debt/equity is conservative at {debt_to_equity:.1f}%.")
        elif debt_to_equity <= 100:
            score += 4
        elif debt_to_equity > 200:
            score -= 10
            weaknesses.append(f"Leverage is elevated at {debt_to_equity:.1f}% debt/equity.")

    trailing_pe = metrics["trailing_pe"]
    if trailing_pe is not None and trailing_pe > 0:
        if trailing_pe <= 15:
            score += 6
            strengths.append(f"Trailing P/E is low at {trailing_pe:.1f}x.")
        elif trailing_pe <= 30:
            score += 3
        elif trailing_pe > 60:
            score -= 4
            weaknesses.append(f"Trailing P/E is rich at {trailing_pe:.1f}x.")

    free_cash_flow = metrics["free_cash_flow"]
    if free_cash_flow is not None:
        if free_cash_flow > 0:
            score += 6
            strengths.append("Free cash flow is positive.")
        else:
            score -= 6
            weaknesses.append("Free cash flow is negative.")

    dividend_yield = metrics["dividend_yield"]
    if dividend_yield is not None and dividend_yield > 0:
        score += 2
        strengths.append(f"Dividend yield is {dividend_yield:.2%}.")

    beta = metrics["beta"]
    if beta is not None and beta > 1.5:
        score -= 3
        weaknesses.append(f"Beta is high at {beta:.2f}, implying above-market volatility.")

    score = max(0, min(100, score))
    if score >= 80:
        rating = RATING_STRONG_BUY
    elif score >= 65:
        rating = RATING_BUY
    elif score >= 45:
        rating = RATING_HOLD
    elif score >= 30:
        rating = RATING_SELL
    else:
        rating = RATING_STRONG_SELL

    missing = [name for name, value in metrics.items() if value is None]
    limitations = [
        "Fundamental data comes from a third-party profile and may be stale or incomplete.",
        "This checklist is not a valuation model and is not investment advice.",
        "Missing metrics reduce confidence; they are not treated as zero.",
    ]
    if len(missing) >= 6:
        limitations.append(
            "Most fundamental metrics are missing, so the rating has low information content."
        )

    return FundamentalReport(
        ticker=symbol,
        generated_at=datetime.now(timezone.utc),
        name=str(payload.get("name") or symbol),
        sector=payload.get("sector"),
        industry=payload.get("industry"),
        currency=payload.get("currency"),
        market_cap=metrics["market_cap"],
        current_price=metrics["current_price"],
        trailing_pe=metrics["trailing_pe"],
        forward_pe=metrics["forward_pe"],
        price_to_book=metrics["price_to_book"],
        profit_margin=metrics["profit_margin"],
        operating_margin=metrics["operating_margin"],
        revenue_growth=metrics["revenue_growth"],
        earnings_growth=metrics["earnings_growth"],
        debt_to_equity=metrics["debt_to_equity"],
        return_on_equity=metrics["return_on_equity"],
        free_cash_flow=metrics["free_cash_flow"],
        dividend_yield=metrics["dividend_yield"],
        beta=metrics["beta"],
        target_mean_price=metrics["target_mean_price"],
        score=score,
        rating=rating,
        strengths=strengths[:8],
        weaknesses=weaknesses[:8],
        missing_metrics=missing,
        limitations=limitations,
    )


class FundamentalAnalysisAgent:
    def __init__(self, provider: FundamentalsProvider) -> None:
        self.provider = provider

    def run(self, ticker: str) -> FundamentalReport:
        try:
            payload = self.provider.fetch_fundamentals(ticker)
        except ProviderError:
            raise
        except Exception as exc:  # provider contract violations become typed errors
            raise ProviderError(
                f"Fundamental data could not be retrieved for {ticker.upper()}"
            ) from exc
        return analyze_fundamentals(ticker, payload)
