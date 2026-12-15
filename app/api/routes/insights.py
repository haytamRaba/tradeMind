"""Explainability, debate, news-sentiment, and fundamental-analysis routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.agents.debate.agent import DebateAgent, DebateResult
from app.agents.fundamental.agent import FundamentalAnalysisAgent, FundamentalReport
from app.agents.news.sentiment import NewsSentimentAgent, NewsSentimentReport
from app.agents.pre_trade import review_pre_trade
from app.agents.rationale.agent import RationaleAgent, TradeRationale
from app.agents.research_agent.graph import ResearchAgent
from app.api.dependencies import (
    get_debate_agent,
    get_fundamental_agent,
    get_news_sentiment_agent,
    get_rationale_agent,
    get_research_agent,
    get_structured_narrator,
)
from app.api.routes.market_data import _raise_market_data_error
from app.api.schemas.insights import DeepResearchResponse, NewsSentimentRequest, PreTradeRequest, PreTradeResponse
from app.agents.shared.structured import StructuredNarrator

router = APIRouter()


@router.get(
    "/agents/rationale/{ticker}",
    response_model=TradeRationale,
    tags=["agents"],
)
def trade_rationale(
    ticker: str,
    period: str = "6mo",
    interval: str = "1d",
    agent: RationaleAgent = Depends(get_rationale_agent),
) -> TradeRationale:
    """Return a structured rationale whose signal always matches the report."""
    try:
        return agent.run(ticker, period=period, interval=interval)
    except Exception as exc:
        _raise_market_data_error(exc)


@router.get(
    "/agents/debate/{ticker}",
    response_model=DebateResult,
    tags=["agents"],
)
def multi_agent_debate(
    ticker: str,
    period: str = "6mo",
    interval: str = "1d",
    agent: DebateAgent = Depends(get_debate_agent),
) -> DebateResult:
    """Run deterministic bull, bear, and risk agents on a research report."""
    try:
        return agent.run(ticker, period=period, interval=interval)
    except Exception as exc:
        _raise_market_data_error(exc)


@router.post(
    "/agents/news/sentiment",
    response_model=NewsSentimentReport,
    tags=["agents"],
)
def news_sentiment(
    request: NewsSentimentRequest,
    agent: NewsSentimentAgent = Depends(get_news_sentiment_agent),
) -> NewsSentimentReport:
    """Score supplied headlines; fetch Yahoo headlines when none are supplied."""
    try:
        return agent.run(
            request.ticker, headlines=request.headlines, limit=request.limit
        )
    except Exception as exc:
        _raise_market_data_error(exc)


@router.get(
    "/agents/news/{ticker}/sentiment",
    response_model=NewsSentimentReport,
    tags=["agents"],
)
def news_sentiment_for_ticker(
    ticker: str,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    agent: NewsSentimentAgent = Depends(get_news_sentiment_agent),
) -> NewsSentimentReport:
    """Fetch recent Yahoo headlines and score their sentiment."""
    try:
        return agent.run(ticker, limit=limit)
    except Exception as exc:
        _raise_market_data_error(exc)


@router.get(
    "/agents/fundamentals/{ticker}",
    response_model=FundamentalReport,
    tags=["agents"],
)
def fundamental_analysis(
    ticker: str,
    agent: FundamentalAnalysisAgent = Depends(get_fundamental_agent),
) -> FundamentalReport:
    """Score the available Yahoo company metrics with an explicit checklist."""
    try:
        return agent.run(ticker)
    except Exception as exc:
        _raise_market_data_error(exc)


@router.get(
    "/agents/deep-research/{ticker}",
    response_model=DeepResearchResponse,
    tags=["agents"],
)
def deep_research(
    ticker: str,
    period: str = "6mo",
    interval: str = "1d",
    include_news: bool = False,
    include_fundamentals: bool = False,
    research_agent: ResearchAgent = Depends(get_research_agent),
    rationale_agent: RationaleAgent = Depends(get_rationale_agent),
    debate_agent: DebateAgent = Depends(get_debate_agent),
    news_agent: NewsSentimentAgent = Depends(get_news_sentiment_agent),
    fundamental_agent: FundamentalAnalysisAgent = Depends(get_fundamental_agent),
) -> dict:
    """Combine the deterministic report, rationale, and debate in one call.

    Optional sections fail independently: a news-provider outage cannot hide
    the research report, and the error is returned in ``errors``.
    """
    try:
        report = research_agent.run(ticker, period=period, interval=interval)
    except Exception as exc:
        _raise_market_data_error(exc)

    rationale = rationale_agent.from_report(report)
    debate = debate_agent.from_report(report)
    result = {
        "report": report.model_dump(mode="json"),
        "rationale": rationale.model_dump(mode="json"),
        "debate": debate.model_dump(mode="json"),
        "news_sentiment": None,
        "fundamentals": None,
        "errors": [],
    }
    if include_news:
        try:
            news = news_agent.run(report.ticker)
            result["news_sentiment"] = news.model_dump(mode="json")
        except Exception as exc:
            result["errors"].append({"section": "news", "message": str(exc)})
    if include_fundamentals:
        try:
            fundamentals = fundamental_agent.run(report.ticker)
            result["fundamentals"] = fundamentals.model_dump(mode="json")
        except Exception as exc:
            result["errors"].append({"section": "fundamentals", "message": str(exc)})
    return result


@router.post(
    "/agents/pre-trade/{ticker}",
    response_model=PreTradeResponse,
    tags=["agents"],
)
def pre_trade_review(
    ticker: str,
    request: PreTradeRequest,
    period: str = "6mo",
    interval: str = "1d",
    research_agent: ResearchAgent = Depends(get_research_agent),
    rationale_agent: RationaleAgent = Depends(get_rationale_agent),
    debate_agent: DebateAgent = Depends(get_debate_agent),
    news_agent: NewsSentimentAgent = Depends(get_news_sentiment_agent),
    fundamental_agent: FundamentalAnalysisAgent = Depends(get_fundamental_agent),
    narrator: StructuredNarrator = Depends(get_structured_narrator),
) -> PreTradeResponse:
    """Retrieve research evidence and tailor a non-executing review to user settings."""
    try:
        report = research_agent.run(ticker, period=period, interval=interval)
    except Exception as exc:
        _raise_market_data_error(exc)
    result = {
        "report": report.model_dump(mode="json"),
        "rationale": rationale_agent.from_report(report).model_dump(mode="json"),
        "debate": debate_agent.from_report(report).model_dump(mode="json"),
        "news_sentiment": None,
        "fundamentals": None,
    }
    if request.focus in {"news", "all"}:
        try:
            result["news_sentiment"] = news_agent.run(report.ticker).model_dump(mode="json")
        except Exception:
            pass
    if request.focus in {"fundamental", "all"}:
        try:
            result["fundamentals"] = fundamental_agent.run(report.ticker).model_dump(mode="json")
        except Exception:
            pass
    return review_pre_trade(report.ticker, result, request, narrator)
