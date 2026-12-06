"""Multi-agent bull/bear/risk debate over a deterministic research report."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

from app.agents.research_agent.graph import ResearchAgent
from app.agents.research_agent.schemas import ResearchReport
from app.agents.shared.llm import report_facts
from app.agents.shared.structured import StructuredNarrator, parse_structured
from app.strategies.base import TradeSignal

DEBATE_INSTRUCTIONS = """You are the debate moderator for a rule-based trading research report.
Return one JSON object with exactly these keys:
  judge_summary: short paragraph (max 100 words),
  confidence: number between 0 and 1,
  risk_flags: array of strings,
  key_disagreements: array of strings.
Use only the supplied facts. Do not change the supplied consensus signal, invent
prices or news, or claim the debate predicts future returns."""


class DebateArgument(BaseModel):
    agent: Literal["bull", "bear", "risk"]
    stance: str
    arguments: list[str]
    confidence: float = Field(ge=0, le=1)


class DebateLLMOutput(BaseModel):
    judge_summary: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    risk_flags: list[str] = Field(default_factory=list)
    key_disagreements: list[str] = Field(default_factory=list)


class DebateResult(BaseModel):
    ticker: str
    generated_at: datetime
    signal: TradeSignal
    bull_case: DebateArgument
    bear_case: DebateArgument
    risk_case: DebateArgument
    judge_summary: str
    confidence: float = Field(ge=0, le=1)
    key_disagreements: list[str]
    risk_flags: list[str]
    source: Literal["deterministic", "openai"] = "deterministic"


def _ratio(numerator: int, total: int) -> float:
    return round(numerator / total, 4) if total else 0.0


def build_debate(report: ResearchReport) -> DebateResult:
    decision = report.decision
    total = decision.buy_votes + decision.sell_votes + decision.hold_votes
    indicators = report.indicators
    latest = report.latest_price
    sma_20 = indicators.get("sma_20")
    macd = indicators.get("macd")
    macd_signal = indicators.get("macd_signal")
    rsi = indicators.get("rsi_14")
    volume_ratio = indicators.get("volume_ratio")

    bull_arguments = [
        f"{result.strategy}: {evidence}"
        for result in decision.strategies
        if result.signal == TradeSignal.BUY
        for evidence in result.evidence[:2]
    ]
    if sma_20 is not None and latest >= sma_20:
        bull_arguments.append(f"Price {latest:.4f} is above SMA(20) {sma_20:.4f}.")
    if macd is not None and macd_signal is not None and macd >= macd_signal:
        bull_arguments.append("MACD is above its signal line.")
    if volume_ratio is not None and volume_ratio >= 1.2:
        bull_arguments.append(f"Participation is elevated at {volume_ratio:.2f}x average volume.")
    if not bull_arguments:
        bull_arguments.append("No bullish strategy or indicator evidence is available.")

    bear_arguments = [
        f"{result.strategy}: {evidence}"
        for result in decision.strategies
        if result.signal == TradeSignal.SELL
        for evidence in result.evidence[:2]
    ]
    if sma_20 is not None and latest < sma_20:
        bear_arguments.append(f"Price {latest:.4f} is below SMA(20) {sma_20:.4f}.")
    if macd is not None and macd_signal is not None and macd < macd_signal:
        bear_arguments.append("MACD is below its signal line.")
    if rsi is not None and rsi >= 70:
        bear_arguments.append(f"RSI(14) at {rsi:.2f} is in overbought territory.")
    if not bear_arguments:
        bear_arguments.append("No bearish strategy or indicator evidence is available.")

    risk_arguments = list(report.limitations)
    volatility = indicators.get("historical_volatility_20")
    if volatility is not None:
        risk_arguments.append(f"Annualized 20-bar volatility is {volatility:.1%}.")
    atr = indicators.get("atr_14")
    if atr is not None and latest > 0:
        risk_arguments.append(f"ATR(14) is {atr / latest:.2%} of the latest close.")
    if decision.buy_votes and decision.sell_votes:
        risk_arguments.append(
            f"Strategy conflict: {decision.buy_votes} BUY vs {decision.sell_votes} SELL votes."
        )
    risk_arguments.append("Signals are rule-based observations, not forecasts.")

    bull = DebateArgument(
        agent="bull",
        stance=f"Argues for {TradeSignal.BUY.value}",
        arguments=bull_arguments[:6],
        confidence=_ratio(decision.buy_votes, total),
    )
    bear = DebateArgument(
        agent="bear",
        stance=f"Argues for {TradeSignal.SELL.value}",
        arguments=bear_arguments[:6],
        confidence=_ratio(decision.sell_votes, total),
    )
    risk = DebateArgument(
        agent="risk",
        stance="Highlights uncertainty and capital-preservation concerns",
        arguments=list(dict.fromkeys(risk_arguments))[:8],
        confidence=round(
            1 - (max(decision.buy_votes, decision.sell_votes) / total) if total else 0.0,
            4,
        ),
    )

    confidence = {
        TradeSignal.BUY: _ratio(decision.buy_votes, total),
        TradeSignal.SELL: _ratio(decision.sell_votes, total),
        TradeSignal.HOLD: _ratio(decision.hold_votes, total),
        TradeSignal.INSUFFICIENT_DATA: 0.0,
    }[report.signal]
    disagreements = []
    if decision.buy_votes and decision.sell_votes:
        disagreements.append("Bull and bear strategies both have active votes.")
    if report.signal == TradeSignal.HOLD and (decision.buy_votes or decision.sell_votes):
        disagreements.append("Directional strategies disagree with the HOLD consensus.")
    if not disagreements:
        disagreements.append("The strategies broadly agree; the main dispute is confidence, not direction.")

    summary = (
        f"The deterministic consensus is {report.signal.value}. The bull case cites "
        f"{len(bull_arguments)} observed factor(s), the bear case cites {len(bear_arguments)}, "
        f"and the risk case identifies {len(risk.arguments)} uncertainty factor(s). "
        "The debate explains the rule-based signal and does not override it."
    )
    return DebateResult(
        ticker=report.ticker,
        generated_at=datetime.now(timezone.utc),
        signal=report.signal,
        bull_case=bull,
        bear_case=bear,
        risk_case=risk,
        judge_summary=summary,
        confidence=confidence,
        key_disagreements=disagreements,
        risk_flags=risk.arguments[:5],
        source="deterministic",
    )


class DebateAgent:
    """Run a three-agent debate, optionally moderated by an LLM."""

    def __init__(
        self,
        research_agent: ResearchAgent,
        narrator: StructuredNarrator | None = None,
    ) -> None:
        self.research_agent = research_agent
        self.narrator = narrator

    def run(
        self, ticker: str, *, period: str = "6mo", interval: str = "1d"
    ) -> DebateResult:
        report = self.research_agent.run(ticker, period=period, interval=interval)
        return self.from_report(report)

    def from_report(self, report: ResearchReport) -> DebateResult:
        baseline = build_debate(report)
        if self.narrator is None or not self.narrator.available:
            return baseline
        payload = self.narrator.request_json(
            instructions=DEBATE_INSTRUCTIONS,
            facts={
                **report_facts(report),
                "bull_case": baseline.bull_case.model_dump(mode="json"),
                "bear_case": baseline.bear_case.model_dump(mode="json"),
                "risk_case": baseline.risk_case.model_dump(mode="json"),
            },
            max_output_tokens=450,
        )
        if not payload:
            return baseline
        parsed = parse_structured(_json(payload), DebateLLMOutput)
        if parsed is None:
            return baseline
        return baseline.model_copy(
            update={
                "judge_summary": parsed.judge_summary,
                "confidence": parsed.confidence,
                "key_disagreements": parsed.key_disagreements or baseline.key_disagreements,
                "risk_flags": parsed.risk_flags or baseline.risk_flags,
                "source": "openai",
            }
        )


def _json(payload: dict) -> str:
    import json

    return json.dumps(payload)
