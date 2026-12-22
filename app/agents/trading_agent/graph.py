"""Trading agent that submits research signals to the paper broker only."""

from __future__ import annotations

from typing import Any

from app.agents.research_agent.schemas import ResearchReport
from app.execution.paper_trading import PaperTradingService
from app.market_data.service import MarketDataService
from app.risk.limits import RiskLimits
from app.strategies.base import TradeSignal


class TradingAgent:
    """Keep research decisions, risk checks, and simulated execution separate."""

    def __init__(
        self,
        paper_trading: PaperTradingService,
        market_data: MarketDataService,
    ) -> None:
        self.paper_trading = paper_trading
        self.market_data = market_data

    def execute(
        self,
        report: ResearchReport,
        *,
        idempotency_key: str,
        portfolio: str = "default",
        risk_limits: RiskLimits | None = None,
        price_currency: str | None = None,
    ) -> dict[str, Any]:
        if report.signal != report.decision.signal:
            raise ValueError("Research signal does not match its strategy decision")
        return self.paper_trading.execute(
            ticker=report.ticker,
            signal=report.signal,
            entry_price=report.latest_price,
            stop_loss=report.proposed_stop_loss,
            take_profit=report.proposed_take_profit,
            idempotency_key=idempotency_key,
            portfolio=portfolio,
            risk_limits=risk_limits,
            price_currency=price_currency,
        )

    def monitor_positions(self, portfolio: str = "default") -> dict[str, Any]:
        snapshot = self.paper_trading.get_portfolio(portfolio)
        refreshed = []
        errors = []
        for position in snapshot["positions"]:
            ticker = position["ticker"]
            try:
                self.market_data.fetch_latest_and_store(ticker)
                refreshed.append(ticker)
            except Exception as exc:
                errors.append({"ticker": ticker, "message": str(exc)})
        exits = self.paper_trading.monitor_protective_levels(
            skip_tickers={item["ticker"] for item in errors}, portfolio=portfolio
        )
        return {"refreshed": refreshed, "errors": errors, "exits": exits}

    def get_portfolio(self, portfolio: str = "default") -> dict[str, Any]:
        return self.paper_trading.get_portfolio(portfolio)

    def get_orders(self, limit: int = 100, portfolio: str = "default") -> list[dict[str, Any]]:
        return self.paper_trading.get_orders(limit, portfolio=portfolio)

    def list_portfolios(self) -> list[dict[str, Any]]:
        return self.paper_trading.list_portfolios()

    def create_portfolio(
        self, name: str, starting_cash: float | None = None, *, currency: str = "USD"
    ) -> dict[str, Any]:
        return self.paper_trading.create_portfolio(name, starting_cash, currency=currency)
