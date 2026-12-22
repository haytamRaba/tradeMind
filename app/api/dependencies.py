"""FastAPI dependencies for market data, agents, and execution routes."""

from collections.abc import Generator
from typing import Annotated
from typing import Any

from fastapi import Depends, Header
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.agents.debate.agent import DebateAgent
from app.agents.fundamental.agent import FundamentalAnalysisAgent
from app.agents.news.sentiment import NewsSentimentAgent, YahooNewsProvider
from app.agents.rationale.agent import RationaleAgent
from app.agents.research_agent.graph import ResearchAgent
from app.agents.shared.llm import ResearchNarrator
from app.agents.shared.structured import StructuredNarrator
from app.agents.trading_agent.graph import TradingAgent
from app.analysis.service import AnalysisService
from app.auto_trading.auto_trader import AutoTrader
from app.config import get_settings
from app.database.session import get_db
from app.execution.paper_trading import PaperTradingService
from app.market_data.providers.yahoo import YahooFinanceProvider
from app.market_data.service import MarketDataService
from app.notifications.telegram import TelegramNotifier


def get_market_data_service(
    session: Session = Depends(get_db),
) -> Generator[MarketDataService, None, None]:
    yield MarketDataService(provider=YahooFinanceProvider(), session=session)


def get_research_agent(
    market_data: MarketDataService = Depends(get_market_data_service),
    model_api_key: Annotated[str | None, Header(alias="X-Model-API-Key")] = None,
) -> ResearchAgent:
    settings = get_settings()
    key = SecretStr(model_api_key) if model_api_key else settings.openai_api_key
    narrator = ResearchNarrator(key, settings.openai_model)
    return ResearchAgent(market_data=market_data, narrator=narrator)


def get_trading_agent(
    session: Session = Depends(get_db),
    market_data: MarketDataService = Depends(get_market_data_service),
) -> TradingAgent:
    return TradingAgent(
        paper_trading=PaperTradingService(session, fx_provider=market_data.provider),
        market_data=market_data,
    )


def get_structured_narrator(
    model_api_key: Annotated[str | None, Header(alias="X-Model-API-Key")] = None,
) -> StructuredNarrator:
    settings = get_settings()
    key = SecretStr(model_api_key) if model_api_key else settings.openai_api_key
    return StructuredNarrator(key, settings.openai_model)


def get_rationale_agent(
    research_agent: ResearchAgent = Depends(get_research_agent),
    narrator: StructuredNarrator = Depends(get_structured_narrator),
) -> RationaleAgent:
    return RationaleAgent(research_agent=research_agent, narrator=narrator)


def get_debate_agent(
    research_agent: ResearchAgent = Depends(get_research_agent),
    narrator: StructuredNarrator = Depends(get_structured_narrator),
) -> DebateAgent:
    return DebateAgent(research_agent=research_agent, narrator=narrator)


def get_news_sentiment_agent(
    narrator: StructuredNarrator = Depends(get_structured_narrator),
) -> NewsSentimentAgent:
    return NewsSentimentAgent(provider=YahooNewsProvider(), narrator=narrator)


def get_fundamental_agent() -> FundamentalAnalysisAgent:
    return FundamentalAnalysisAgent(provider=YahooFinanceProvider())


def get_telegram_notifier() -> TelegramNotifier | None:
    """Build a TelegramNotifier from settings, or None if not configured."""
    settings = get_settings()
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        return None
    return TelegramNotifier(
        bot_token=settings.telegram_bot_token,
        chat_id=settings.telegram_chat_id,
    )


def get_analysis_service(
    session: Session = Depends(get_db),
) -> AnalysisService:
    market_data = next(get_market_data_service(session))
    research_agent = get_research_agent(market_data)
    return AnalysisService(market_data=market_data, research_agent=research_agent, session=session)


_AUTO_TRADER_CONFIG: dict[str, Any] = {
    "watchlist": ["MSFT", "AAPL", "NVDA"],
    "dry_run": True,
    "kill_switch": False,
    "max_daily_trades": 5,
    "cooldown_minutes": 60,
    "max_positions": 10,
    "enabled": True,
    "daily_trade_count": 0,
    "last_trade_time": {},
    "decisions": [],
}


def get_auto_trader(
    session: Session = Depends(get_db),
    trading_agent: TradingAgent = Depends(get_trading_agent),
    analysis_service: AnalysisService = Depends(get_analysis_service),
) -> AutoTrader:
    """Build the auto-trader for this request, preserving configured guard state."""
    cfg = _AUTO_TRADER_CONFIG
    trader = AutoTrader(
        session=session,
        trading_agent=trading_agent,
        analysis_service=analysis_service,
        watchlist=list(cfg["watchlist"]),
        dry_run=bool(cfg["dry_run"]),
        kill_switch=bool(cfg["kill_switch"]),
        max_daily_trades=int(cfg["max_daily_trades"]),
        cooldown_minutes=int(cfg["cooldown_minutes"]),
        max_positions=int(cfg["max_positions"]),
    )
    trader.enabled = bool(cfg["enabled"])
    trader.daily_trade_count = int(cfg["daily_trade_count"])
    trader.last_trade_time = dict(cfg["last_trade_time"])
    trader.decisions = list(cfg["decisions"])
    return trader


def persist_auto_trader_config(trader: AutoTrader) -> None:
    """Mirror mutable guard state back into the shared config so it survives requests."""
    _AUTO_TRADER_CONFIG.update(
        {
            "watchlist": list(trader.watchlist),
            "dry_run": bool(trader.dry_run),
            "kill_switch": bool(trader.kill_switch),
            "max_daily_trades": int(trader.max_daily_trades),
            "cooldown_minutes": int(trader.cooldown_minutes),
            "max_positions": int(trader.max_positions),
            "enabled": bool(trader.enabled),
            "daily_trade_count": int(trader.daily_trade_count),
            "last_trade_time": dict(trader.last_trade_time),
            "decisions": list(trader.decisions[-500:]),
        }
    )
