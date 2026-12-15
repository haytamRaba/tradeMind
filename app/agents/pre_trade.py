"""Evidence retrieval and user-configured pre-trade review."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from app.api.schemas.insights import PreTradeRequest, PreTradeResponse, RetrievedEvidence

if TYPE_CHECKING:
    from app.agents.shared.structured import StructuredNarrator

_FOCUS_TERMS = {
    "technical": {"technical", "strategy", "signal", "indicator", "price", "trend"},
    "fundamental": {"fundamental", "company", "revenue", "earnings", "valuation"},
    "news": {"news", "headline", "sentiment", "market"},
    "risk": {"risk", "bear", "drawdown", "volatility", "invalidation"},
    "all": set(),
}


def _words(value: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", value.lower()) if len(word) > 2}


def _documents(research: dict[str, Any]) -> list[RetrievedEvidence]:
    docs: list[RetrievedEvidence] = []

    def add(source: str, category: str, value: Any) -> None:
        if isinstance(value, str) and value.strip():
            docs.append(RetrievedEvidence(source=source, category=category, content=value.strip()))
        elif isinstance(value, list):
            for item in value:
                add(source, category, item)

    report = research.get("report") or {}
    rationale = research.get("rationale") or {}
    debate = research.get("debate") or {}
    news = research.get("news_sentiment") or {}
    fundamentals = research.get("fundamentals") or {}
    add("Research summary", "technical", report.get("interpretation"))
    for strategy in (report.get("decision") or {}).get("strategies", []):
        add(str(strategy.get("strategy", "Strategy")), "technical", strategy.get("evidence"))
    add("Rationale", "fundamental", rationale.get("thesis"))
    add("Key factors", "fundamental", rationale.get("key_factors"))
    add("Risks", "risk", rationale.get("risks"))
    add("Invalidation conditions", "risk", rationale.get("invalidation_conditions"))
    add("Debate summary", "risk", debate.get("judge_summary"))
    for case in ("bull_case", "bear_case", "risk_case"):
        add(case.replace("_", " ").title(), "risk", (debate.get(case) or {}).get("arguments"))
    add("News sentiment", "news", news.get("summary"))
    add("Recent headlines", "news", [h.get("headline", "") for h in news.get("headlines", [])])
    add("Fundamental strengths", "fundamental", fundamentals.get("strengths"))
    add("Fundamental weaknesses", "fundamental", fundamentals.get("weaknesses"))
    return docs


def review_pre_trade(
    ticker: str,
    research: dict[str, Any],
    parameters: PreTradeRequest,
    narrator: StructuredNarrator | None = None,
) -> PreTradeResponse:
    """Retrieve evidence by user focus/question and form a cited review."""
    query_words = _words(parameters.question)
    focus_terms = _FOCUS_TERMS[parameters.focus]
    docs = _documents(research)
    ranked = sorted(
        docs,
        key=lambda doc: (
            len(_words(doc.content) & query_words)
            + (3 if doc.category in focus_terms else 0)
            + (1 if parameters.risk_profile == "conservative" and doc.category == "risk" else 0)
        ),
        reverse=True,
    )
    evidence = ranked[:6]
    report = research.get("report") or {}
    signal = str(report.get("signal", "INSUFFICIENT_DATA"))
    considerations = [
        f"For a {parameters.horizon}-term horizon and {parameters.risk_profile} risk profile, treat the signal as one input and compare it with your stated {parameters.objective.replace('_', ' ')} objective."
    ]
    considerations.extend(doc.content for doc in evidence if doc.category == "risk")
    if not any(doc.category == "risk" for doc in evidence):
        considerations.append("No risk evidence matched this focus; review the full risk analysis before acting.")
    summary = (
        f"Retrieved {len(evidence)} relevant research items for {ticker.upper()} using your "
        f"{parameters.focus} focus and {parameters.risk_profile} risk profile. "
        f"The underlying research signal is {signal}; this review does not make or execute a trade decision."
    )
    source = "retrieval"
    if narrator and evidence:
        generated = narrator.request_json(
            instructions=(
                "You are a pre-trade research assistant. Synthesize only the supplied retrieved evidence "
                "and user parameters. Do not invent facts, make a buy/sell recommendation, or execute trades. "
                'Return JSON with keys summary (string) and considerations (array of strings).'
            ),
            facts={
                "ticker": ticker.upper(),
                "parameters": parameters.model_dump(mode="json"),
                "signal": signal,
                "retrieved_evidence": [item.model_dump() for item in evidence],
            },
            max_output_tokens=300,
        )
        if generated and isinstance(generated.get("summary"), str) and isinstance(generated.get("considerations"), list):
            summary = generated["summary"]
            considerations = [str(value) for value in generated["considerations"] if value]
            source = "openai"
    return PreTradeResponse(
        ticker=ticker.upper(),
        signal=signal,
        summary=summary,
        considerations=considerations,
        parameters=parameters,
        evidence=evidence,
        generated_at=datetime.now(timezone.utc).isoformat(),
        source=source,
    )
