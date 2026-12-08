"""Deterministic news-headline sentiment with optional LLM narration.

Sentiment is computed with a small, explicit finance lexicon.  That keeps the
score reproducible and testable offline; an LLM may only add a summary, never
change the score or the trading signal.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Literal, Protocol

import yfinance as yf
from pydantic import BaseModel, Field

from app.agents.shared.structured import StructuredNarrator, parse_structured
from app.market_data.providers.interfaces import ProviderError, ProviderInvalidTicker

POSITIVE_TERMS = frozenset(
    {
        "beat", "beats", "record", "growth", "grew", "upgrade", "upgraded",
        "profit", "profits", "profitable", "surge", "surged", "rally", "rallied",
        "strong", "stronger", "gains", "gained", "buyback", "dividend", "exceeds",
        "expansion", "expands", "optimistic", "outperform", "outperformed",
        "raised", "raises", "wins", "won", "partnership", "approval", "approved",
        "breakthrough", "bullish", "accelerates", "accelerating", "resilient",
        "momentum", "innovation", "efficiency", "demand", "upside",
    }
)
NEGATIVE_TERMS = frozenset(
    {
        "miss", "misses", "missed", "downgrade", "downgraded", "loss", "losses",
        "decline", "declined", "slump", "slumped", "crash", "crashed", "weak",
        "weaker", "warns", "warning", "warned", "lawsuit", "fraud",
        "investigation", "probe", "recall", "layoffs", "bankruptcy", "bearish",
        "plunge", "plunged", "cut", "cuts", "fell", "falls", "risk", "risks",
        "sanction", "sanctions", "shortage", "delay", "delays", "halt", "halts",
        "pressure", "slowdown", "disappoints", "disappointing", "volatile",
    }
)

SENTIMENT_INSTRUCTIONS = """You summarize a deterministic news-sentiment result.
Return one JSON object with exactly these keys:
  summary: short paragraph (max 80 words),
  caveats: array of strings.
Use only the supplied headlines and scores. Do not change the sentiment signal,
invent facts, or predict the stock's return."""


class HeadlineAnalysis(BaseModel):
    headline: str
    score: float = Field(ge=-1, le=1)
    label: Literal["positive", "negative", "neutral"]
    positive_terms: list[str]
    negative_terms: list[str]


class NewsSentimentReport(BaseModel):
    ticker: str
    generated_at: datetime
    analyzed: int = Field(ge=0)
    positive: int = Field(ge=0)
    negative: int = Field(ge=0)
    neutral: int = Field(ge=0)
    mean_score: float = Field(ge=-1, le=1)
    signal: Literal["BULLISH", "BEARISH", "NEUTRAL"]
    confidence: float = Field(ge=0, le=1)
    summary: str
    headlines: list[HeadlineAnalysis]
    caveats: list[str]
    source: Literal["deterministic", "openai"] = "deterministic"


class NewsLLMOutput(BaseModel):
    summary: str = Field(min_length=1)
    caveats: list[str] = Field(default_factory=list)


class NewsProvider(Protocol):
    def fetch_news(self, ticker: str, *, limit: int = 20) -> list[str]: ...


class YahooNewsProvider:
    """Fetch recent Yahoo Finance headlines for a ticker."""

    def fetch_news(self, ticker: str, *, limit: int = 20) -> list[str]:
        symbol = ticker.strip().upper()
        if not symbol or len(symbol) > 12:
            raise ProviderInvalidTicker("A valid ticker symbol is required")
        try:
            raw_items = yf.Ticker(symbol).news or []
        except Exception as exc:
            raise ProviderError(f"Yahoo Finance news could not be retrieved for {symbol}") from exc
        headlines: list[str] = []
        for item in raw_items:
            title = _headline_from_item(item)
            if title and title not in headlines:
                headlines.append(title)
            if len(headlines) >= max(1, min(limit, 100)):
                break
        return headlines


def _headline_from_item(item: Any) -> str:
    if not isinstance(item, dict):
        return ""
    content = item.get("content")
    if isinstance(content, dict):
        return str(content.get("title") or content.get("summary") or "").strip()
    return str(item.get("title") or item.get("headline") or "").strip()


def analyze_headlines(ticker: str, headlines: list[str]) -> NewsSentimentReport:
    """Score headlines with the finance lexicon and persist every match."""
    analyses: list[HeadlineAnalysis] = []
    for headline in headlines:
        clean = " ".join(str(headline).split())
        if not clean:
            continue
        tokens = set(re.findall(r"[a-z']+", clean.lower()))
        positives = sorted(tokens & POSITIVE_TERMS)
        negatives = sorted(tokens & NEGATIVE_TERMS)
        matches = len(positives) + len(negatives)
        score = (len(positives) - len(negatives)) / matches if matches else 0.0
        label: Literal["positive", "negative", "neutral"] = (
            "positive" if score > 0.1 else "negative" if score < -0.1 else "neutral"
        )
        analyses.append(
            HeadlineAnalysis(
                headline=clean[:400],
                score=round(score, 4),
                label=label,
                positive_terms=positives,
                negative_terms=negatives,
            )
        )

    analyzed = len(analyses)
    positive = sum(1 for item in analyses if item.label == "positive")
    negative = sum(1 for item in analyses if item.label == "negative")
    neutral = analyzed - positive - negative
    mean_score = round(sum(item.score for item in analyses) / analyzed, 4) if analyzed else 0.0
    matching = positive + negative
    coverage = matching / analyzed if analyzed else 0.0
    confidence = (
        round(min(1.0, 0.4 * coverage + 0.6 * abs(mean_score)), 4) if analyzed else 0.0
    )
    if analyzed and mean_score >= 0.12 and positive > negative:
        signal: Literal["BULLISH", "BEARISH", "NEUTRAL"] = "BULLISH"
    elif analyzed and mean_score <= -0.12 and negative > positive:
        signal = "BEARISH"
    else:
        signal = "NEUTRAL"

    if not analyzed:
        summary = f"No headlines were supplied for {ticker.upper()}."
    elif signal == "BULLISH":
        summary = (
            f"{positive} of {analyzed} headlines read as positive and {negative} as "
            f"negative for {ticker.upper()}; the lexicon signal is BULLISH."
        )
    elif signal == "BEARISH":
        summary = (
            f"{negative} of {analyzed} headlines read as negative and {positive} as "
            f"positive for {ticker.upper()}; the lexicon signal is BEARISH."
        )
    else:
        summary = (
            f"Headline sentiment for {ticker.upper()} is mixed or neutral "
            f"({positive} positive, {negative} negative, {neutral} neutral)."
        )

    caveats = [
        "A finance lexicon ignores context, sarcasm, and article bodies.",
        "Headlines may be incomplete, duplicated, or stale.",
        "News sentiment is contextual evidence, not a trading instruction.",
    ]
    return NewsSentimentReport(
        ticker=ticker.upper(),
        generated_at=datetime.now(timezone.utc),
        analyzed=analyzed,
        positive=positive,
        negative=negative,
        neutral=neutral,
        mean_score=mean_score,
        signal=signal,
        confidence=confidence,
        summary=summary,
        headlines=analyses[:50],
        caveats=caveats,
        source="deterministic",
    )


class NewsSentimentAgent:
    def __init__(
        self,
        *,
        provider: NewsProvider | None = None,
        narrator: StructuredNarrator | None = None,
    ) -> None:
        self.provider = provider
        self.narrator = narrator

    def run(
        self, ticker: str, *, headlines: list[str] | None = None, limit: int = 20
    ) -> NewsSentimentReport:
        items = list(headlines or [])
        if not items and self.provider is not None:
            items = self.provider.fetch_news(ticker, limit=limit)
        report = analyze_headlines(ticker, items)
        if self.narrator is None or not self.narrator.available or not report.analyzed:
            return report
        payload = self.narrator.request_json(
            instructions=SENTIMENT_INSTRUCTIONS,
            facts=report.model_dump(mode="json"),
            max_output_tokens=300,
        )
        if not payload:
            return report
        parsed = parse_structured(_json(payload), NewsLLMOutput)
        if parsed is None:
            return report
        return report.model_copy(
            update={
                "summary": parsed.summary,
                "caveats": parsed.caveats or report.caveats,
                "source": "openai",
            }
        )


def _json(payload: dict) -> str:
    import json

    return json.dumps(payload)
