from datetime import timedelta

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.agents.research_agent.graph import ResearchAgent
from app.agents.shared.llm import ResearchNarrator
from app.agents.trading_agent.graph import TradingAgent
from app.config import Settings
from app.database.models import Base
from app.execution.paper_trading import PaperTradingService
from app.market_data.service import MarketDataService


pytestmark = pytest.mark.integration


class RisingMarketProvider:
    def __init__(self):
        self.index = pd.date_range("2025-01-01", periods=60, freq="D", tz="UTC")
        closes = [100 + offset for offset in range(60)]
        self.history = pd.DataFrame(
            {
                "Open": [close - 0.25 for close in closes],
                "High": [close + 1 for close in closes],
                "Low": [close - 1 for close in closes],
                "Close": closes,
                "Volume": [100_000] * len(closes),
            },
            index=self.index,
        )

    def fetch_history(self, ticker, **_):
        return {ticker: self.history.copy()}

    def fetch_company_info(self, _ticker):
        return {"name": "Microsoft", "currency": "USD"}

    def fetch_latest(self, _ticker):
        timestamp = self.index[-1] + timedelta(days=1)
        return {
            "timestamp": timestamp.isoformat(),
            "open": 150,
            "high": 151,
            "low": 149,
            "close": 150,
            "volume": 100_000,
        }


def test_market_data_research_trade_and_monitor_pipeline():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    provider = RisingMarketProvider()

    with Session(engine) as session:
        market_data = MarketDataService(provider=provider, session=session)
        research = ResearchAgent(market_data, ResearchNarrator(None, "unused"))
        paper_trading = PaperTradingService(
            session, settings=Settings(paper_spread_bps=0, paper_slippage_bps=0, paper_fee_bps=0, paper_initial_cash=100_000)
        )
        trading = TradingAgent(paper_trading, market_data)

        report = research.run("msft", period="6mo", interval="1d")
        order = trading.execute(report, idempotency_key="pipeline-buy")
        portfolio_after_buy = trading.get_portfolio()
        monitored = trading.monitor_positions()

        assert report.signal.value == "BUY"
        assert order["status"] == "FILLED"
        assert len(portfolio_after_buy["positions"]) == 1
        assert monitored["refreshed"] == ["MSFT"]
        assert monitored["errors"] == []
        assert len(monitored["exits"]) == 1
        assert "stop crossed" in monitored["exits"][0]["message"].lower()
        assert trading.get_portfolio()["positions"] == []
        assert [item["side"] for item in trading.get_orders()] == ["SELL", "BUY"]

    engine.dispose()
