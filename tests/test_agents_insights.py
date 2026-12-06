"""Rationale, debate, news-sentiment, and fundamental-agent tests."""

from pydantic import BaseModel

from app.agents.debate.agent import DebateAgent, build_debate
from app.agents.fundamental.agent import (
    FundamentalAnalysisAgent,
    analyze_fundamentals,
)
from app.agents.news.sentiment import (
    NewsSentimentAgent,
    YahooNewsProvider,
    analyze_headlines,
)
from app.agents.rationale.agent import RationaleAgent, deterministic_rationale
from app.agents.research_agent.nodes import build_research_report
from app.agents.shared.structured import extract_json_object, parse_structured


def make_bars(count: int = 100) -> list[dict]:
    bars = []
    for index in range(count):
        close = 100 + index * 0.8
        bars.append(
            {
                "timestamp": f"2024-{1 + index // 28:02d}-{1 + index % 28:02d}T00:00:00+00:00",
                "open": close - 0.5,
                "high": close + 1.0,
                "low": close - 1.0,
                "close": close,
                "volume": 100_000 + index * 1_000,
            }
        )
    return bars


def make_report():
    return build_research_report("MSFT", make_bars(), [])


def test_rationale_preserves_the_deterministic_signal():
    report = make_report()
    rationale = deterministic_rationale(report)

    assert rationale.ticker == "MSFT"
    assert rationale.signal == report.signal
    assert 0 <= rationale.confidence <= 1
    assert rationale.thesis
    assert rationale.key_factors
    assert rationale.risks
    assert rationale.invalidation_conditions
    assert rationale.source == "deterministic"

    agent = RationaleAgent(research_agent=None, narrator=None)
    assert agent.from_report(report).model_dump() == rationale.model_dump()


def test_debate_lists_bull_bear_and_risk_cases_without_changing_the_signal():
    report = make_report()
    debate = build_debate(report)

    assert debate.signal == report.signal
    assert debate.bull_case.agent == "bull"
    assert debate.bear_case.agent == "bear"
    assert debate.risk_case.agent == "risk"
    assert debate.bull_case.arguments
    assert debate.bear_case.arguments
    assert debate.risk_case.arguments
    assert debate.risk_flags
    assert 0 <= debate.confidence <= 1
    assert "does not override" in debate.judge_summary

    agent = DebateAgent(research_agent=None, narrator=None)
    regenerated = agent.from_report(report)
    assert regenerated.model_dump(exclude={"generated_at"}) == debate.model_dump(
        exclude={"generated_at"}
    )


def test_news_lexicon_classifies_positive_and_negative_headlines():
    bullish = analyze_headlines(
        "msft",
        [
            "Microsoft beats estimates with record profit growth",
            "Analysts upgrade MSFT after strong demand",
        ],
    )
    bearish = analyze_headlines(
        "msft",
        [
            "Microsoft misses estimates as sales decline",
            "Regulators open investigation and warn of sanctions",
        ],
    )

    assert bullish.signal == "BULLISH"
    assert bullish.positive == 2
    assert bullish.mean_score > 0
    assert bullish.ticker == "MSFT"
    assert bearish.signal == "BEARISH"
    assert bearish.negative == 2
    assert bearish.mean_score < 0


def test_news_neutral_and_empty_inputs_are_explicit():
    neutral = analyze_headlines("AAPL", ["Company schedules annual meeting"])
    empty = analyze_headlines("AAPL", [])

    assert neutral.signal == "NEUTRAL"
    assert neutral.analyzed == 1
    assert neutral.mean_score == 0
    assert empty.analyzed == 0
    assert empty.confidence == 0
    assert "no headlines" in empty.summary.lower()


class FakeNewsProvider:
    def __init__(self, headlines):
        self.headlines = headlines
        self.calls = 0

    def fetch_news(self, ticker: str, *, limit: int = 20) -> list[str]:
        self.calls += 1
        return self.headlines[:limit]


def test_news_agent_fetches_only_when_headlines_are_not_supplied():
    provider = FakeNewsProvider(["Stock surges after upgrade"])
    agent = NewsSentimentAgent(provider=provider, narrator=None)

    supplied = agent.run("MSFT", headlines=["Stock plunges after downgrade"])
    assert supplied.signal == "BEARISH"
    assert provider.calls == 0

    fetched = agent.run("MSFT")
    assert fetched.signal == "BULLISH"
    assert provider.calls == 1
    assert isinstance(YahooNewsProvider(), YahooNewsProvider)


def test_fundamental_checklist_scores_present_metrics_and_lists_missing_ones():
    strong = analyze_fundamentals(
        "aapl",
        {
            "name": "Apple Inc.",
            "sector": "Technology",
            "profit_margin": 0.25,
            "operating_margin": 0.20,
            "return_on_equity": 0.30,
            "revenue_growth": 0.25,
            "earnings_growth": 0.30,
            "debt_to_equity": 30,
            "trailing_pe": 12,
            "free_cash_flow": 10_000_000,
            "dividend_yield": 0.02,
            "beta": 1.0,
        },
    )
    unknown = analyze_fundamentals("AAPL", {})

    assert strong.ticker == "AAPL"
    assert strong.rating == "STRONG_BUY"
    assert strong.score == 100
    assert strong.strengths
    assert strong.weaknesses == []
    assert strong.missing_metrics

    assert unknown.rating == "HOLD"
    assert unknown.score == 50
    assert len(unknown.missing_metrics) >= 6
    assert any("low information" in item for item in unknown.limitations)


class FakeFundamentalsProvider:
    def __init__(self, payload):
        self.payload = payload

    def fetch_fundamentals(self, ticker: str | None = None) -> dict:
        return self.payload


def test_fundamental_agent_delegates_to_the_provider():
    agent = FundamentalAnalysisAgent(
        provider=FakeFundamentalsProvider({"name": "Test Corp", "profit_margin": 0.3})
    )
    report = agent.run("test")

    assert report.ticker == "TEST"
    assert report.name == "Test Corp"
    assert report.score > 50


class SampleSchema(BaseModel):
    value: int


def test_structured_json_parsing_tolerates_fences_but_rejects_invalid_shapes():
    assert extract_json_object('```json\n{"value": 3}\n```') == {"value": 3}
    assert extract_json_object("Here is the answer: {\"value\": 4}") == {"value": 4}
    assert extract_json_object("not json") is None

    parsed = parse_structured('```json\n{"value": 3}\n```', SampleSchema)
    assert parsed is not None and parsed.value == 3
    assert parse_structured('{"value": "wrong"}', SampleSchema) is None
    assert parse_structured('{"unknown": 1}', SampleSchema) is None
