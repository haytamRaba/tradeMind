"""Periodically refresh and match open paper limit orders."""

import asyncio
import logging

from sqlalchemy import select

from app.config import Settings
from app.database.models import PaperLimitOrder, PaperPortfolio, Stock
from app.database.session import session_scope
from app.execution.limit_orders import LimitOrderService
from app.execution.paper_trading import PaperTradingService
from app.market_data.providers.yahoo import YahooFinanceProvider
from app.market_data.service import MarketDataService

logger = logging.getLogger(__name__)


class PaperLimitRunner:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._stop = asyncio.Event()
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        if self.settings.paper_limit_matching_enabled and self._task is None:
            self._stop.clear()
            self._task = asyncio.create_task(self._run(), name="paper-limit-matching")

    async def stop(self) -> None:
        self._stop.set()
        if self._task is not None:
            await self._task
            self._task = None

    async def _run(self) -> None:
        while not self._stop.is_set():
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self.settings.paper_limit_matching_seconds)
            except asyncio.TimeoutError:
                try:
                    await asyncio.to_thread(self.run_once)
                except Exception:
                    logger.exception("Paper limit matching failed")

    def run_once(self) -> None:
        with session_scope() as session:
            orders = list(session.execute(
                select(PaperLimitOrder.id, PaperPortfolio.name, Stock.symbol)
                .join(PaperPortfolio, PaperPortfolio.id == PaperLimitOrder.portfolio_id)
                .join(Stock, Stock.id == PaperLimitOrder.stock_id)
                .where(PaperLimitOrder.status.in_(["OPEN", "PARTIAL"]))
                .order_by(PaperLimitOrder.id)
            ))
        for symbol in dict.fromkeys(row.symbol for row in orders):
            try:
                with session_scope() as session:
                    MarketDataService(YahooFinanceProvider(), session).fetch_latest_and_store(symbol)
            except Exception:
                logger.exception("Could not refresh paper limit quote for %s", symbol)
                continue
            for row in (row for row in orders if row.symbol == symbol):
                try:
                    with session_scope() as session:
                        provider = YahooFinanceProvider()
                        paper = PaperTradingService(session, settings=self.settings, fx_provider=provider)
                        LimitOrderService(paper).match(row.name, row.id)
                except Exception:
                    logger.exception("Could not match paper limit order %s", row.id)
