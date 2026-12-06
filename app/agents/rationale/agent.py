"""Structured trade-rationale generation with deterministic fallbacks."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.agents.research_agent.graph import ResearchAgent
from app.agents.research_agent.schemas import ResearchReport
from app.agents.shared.llm import report_facts
from app.agents.shared.structured import StructuredNarrator, parse_structured
from app.strategies.base import TradeSignal

RATIONALE_INSTRUCTIONS = """You explain an already-computed trading research report.
Return one JSON object with exactly these keys:
  thesis: short paragraph (max 120 words),
  confidence: number between 0 and 1,
  key_factors: array of strings,
  risks: array of strings,
  invalidation_conditions: array of strings.
Use only the supplied facts. Never change the supplied signal, invent prices or
company facts, or predict returns. State uncertainty explicitly."""


class TradeRationale(BaseModel):
    ticker: str
    signal: TradeSignal
    thesis: str
    confidence: float = Field(ge=0, le=1)
    key_factors: list[str]
    risks: list[str]
    invalidation_conditions: list[str]
    source: Literal["deterministic", "openai"] = "deterministic"


class RationaleLLMOutput(BaseModel):
    thesis: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    key_factors: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    invalidation_conditions: list[str] = Field(default_factory=list)


def deterministic_rationale(report: ResearchReport) -> TradeRationale:
    """Build a rationale from the report's own evidence, without an LLM."""
    decision = report.decision
    total_votes = decision.buy_votes + decision.sell_votes + decision.hold_votes
    signal = report.signal
    aligned = [
        result
        for result in decision.strategies
        if result.signal == signal and signal != TradeSignal.INSUFFICIENT_DATA
    ]
    key_factors = [
        f"{result.strategy}: {evidence}"
        for result in aligned
        for evidence in result.evidence[:2]
    ]
    indicators = report.indicators
    sma_20 = indicators.get("sma_20")
    sma_50 = indicators.get("sma_50")
    rsi = indicators.get("rsi_14")
    macd = indicators.get("macd")
    macd_signal = indicators.get("macd_signal")
    volume_ratio = indicators.get("volume_ratio")
    if sma_20 is not None and sma_50 is not None:
        key_factors.append(
            "Trend structure: close is "
            f"{'above' if report.latest_price >= sma_20 else 'below'} the 20-bar SMA; "
            f"20-bar SMA is {'above' if sma_20 >= sma_50 else 'below'} the 50-bar SMA."
        )
    if rsi is not None:
        key_factors.append(f"RSI(14) is {rsi:.2f}.")
    if macd is not None and macd_signal is not None:
        key_factors.append(
            f"MACD is {'above' if macd >= macd_signal else 'below'} its signal line."
        )
    if volume_ratio is not None:
        key_factors.append(f"Volume is {volume_ratio:.2f}x its 20-bar average.")
    if not key_factors:
        key_factors.append("No strategy or indicator evidence is available yet.")

    if total_votes == 0:
        confidence = 0.0
    elif signal == TradeSignal.BUY:
        confidence = decision.buy_votes / total_votes
    elif signal == TradeSignal.SELL:
        confidence = decision.sell_votes / total_votes
    elif signal == TradeSignal.HOLD:
        confidence = decision.hold_votes / total_votes
    else:
        confidence = 0.0

    risks = list(report.limitations)
    if decision.buy_votes and decision.sell_votes:
        risks.append("Strategies disagree, so the consensus signal is fragile.")
    volatility = indicators.get("historical_volatility_20")
    if volatility is not None and volatility > 0.40:
        risks.append(f"Historical volatility is elevated at {volatility:.1%} annualized.")
    atr = indicators.get("atr_14")
    if atr is not None and report.latest_price > 0:
        risks.append(f"ATR(14) is {atr / report.latest_price:.2%} of the latest close.")
    if report.signal in {TradeSignal.BUY, TradeSignal.SELL} and report.proposed_stop_loss is None:
        risks.append("No valid protective stop could be derived from the available indicators.")

    invalidation: list[str] = []
    if signal == TradeSignal.BUY:
        if report.proposed_stop_loss is not None:
            invalidation.append(
                f"A close below the proposed stop at {report.proposed_stop_loss:.4f} invalidates the long thesis."
            )
        if sma_20 is not None:
            invalidation.append(f"The bullish trend weakens if price closes below SMA(20)={sma_20:.4f}.")
    elif signal == TradeSignal.SELL:
        if sma_20 is not None:
            invalidation.append(f"The bearish thesis weakens if price closes above SMA(20)={sma_20:.4f}.")
        invalidation.append("A shift to a BUY/HOLD consensus invalidates the bearish case.")
    else:
        invalidation.append("A new multi-strategy BUY or SELL consensus replaces the current HOLD.")
    invalidation.append("The signal is invalidated when new data reverses the aligned strategy votes.")

    thesis = (
        f"{report.ticker} has a deterministic {signal.value} consensus with "
        f"{decision.buy_votes} BUY, {decision.sell_votes} SELL, and "
        f"{decision.hold_votes} HOLD votes. "
        f"{key_factors[0]} This is a rule-based observation, not a prediction or "
        f"an instruction to trade."
    )
    return TradeRationale(
        ticker=report.ticker,
        signal=signal,
        thesis=thesis,
        confidence=round(max(0.0, min(1.0, confidence)), 4),
        key_factors=key_factors[:8],
        risks=list(dict.fromkeys(risks))[:8],
        invalidation_conditions=invalidation[:5],
        source="deterministic",
    )


class RationaleAgent:
    """Generate a trade rationale, optionally refining it with an LLM."""

    def __init__(
        self,
        research_agent: ResearchAgent,
        narrator: StructuredNarrator | None = None,
    ) -> None:
        self.research_agent = research_agent
        self.narrator = narrator

    def run(
        self, ticker: str, *, period: str = "6mo", interval: str = "1d"
    ) -> TradeRationale:
        report = self.research_agent.run(ticker, period=period, interval=interval)
        return self.from_report(report)

    def from_report(self, report: ResearchReport) -> TradeRationale:
        baseline = deterministic_rationale(report)
        if self.narrator is None or not self.narrator.available:
            return baseline
        payload = self.narrator.request_json(
            instructions=RATIONALE_INSTRUCTIONS,
            facts={**report_facts(report), "required_signal": report.signal.value},
            max_output_tokens=450,
        )
        if not payload:
            return baseline
        # The signal is never taken from the model; only explanatory fields are.
        payload.pop("signal", None)
        payload.pop("ticker", None)
        payload.pop("source", None)
        parsed = parse_structured(
            _dump(payload), RationaleLLMOutput
        )
        if parsed is None:
            return baseline
        return baseline.model_copy(
            update={
                "thesis": parsed.thesis,
                "confidence": parsed.confidence,
                "key_factors": parsed.key_factors or baseline.key_factors,
                "risks": parsed.risks or baseline.risks,
                "invalidation_conditions": (
                    parsed.invalidation_conditions or baseline.invalidation_conditions
                ),
                "source": "openai",
            }
        )


def _dump(payload: dict[str, Any]) -> str:
    import json

    return json.dumps(payload)
