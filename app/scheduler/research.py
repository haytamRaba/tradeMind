"""Scheduled research runs with persisted alerts.

The scheduler is intentionally opt-in (``SCHEDULED_RESEARCH_ENABLED=false`` by
default).  When enabled it runs in the FastAPI lifespan, uses short-lived
database sessions, and never overlaps two runs of the same job.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from app.alerts.service import AlertService
from app.agents.research_agent.graph import ResearchAgent
from app.agents.shared.llm import ResearchNarrator
from app.agents.trading_agent.graph import TradingAgent
from app.config import Settings, get_settings
from app.database.session import session_scope
from app.execution.paper_trading import PaperTradingService
from app.market_data.providers.yahoo import YahooFinanceProvider
from app.market_data.service import MarketDataService
from app.strategies.base import TradeSignal

logger = logging.getLogger(__name__)


class ScheduledResearchRunner:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._task: asyncio.Task | None = None
        self._stop = asyncio.Event()

    @property
    def enabled(self) -> bool:
        return self.settings.scheduled_research_enabled

    def start(self) -> asyncio.Task | None:
        if not self.enabled or self._task is not None:
            return self._task
        self._stop.clear()
        self._task = asyncio.create_task(
            self._loop(), name="trademind-scheduled-research"
        )
        logger.info(
            "Scheduled research started for %s every %s minutes",
            ", ".join(self.settings.scheduled_research_ticker_list),
            self.settings.scheduled_research_interval_minutes,
        )
        return self._task

    async def stop(self) -> None:
        self._stop.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _loop(self) -> None:
        interval = max(1, self.settings.scheduled_research_interval_minutes) * 60
        while not self._stop.is_set():
            try:
                await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # keep the loop alive across transient failures
                logger.exception("Scheduled research run failed: %s", exc)
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=interval)
            except asyncio.TimeoutError:
                continue

    async def run_once(self) -> list[dict[str, Any]]:
        """Run every configured ticker in a worker thread.

        The market-data and narration clients are synchronous; offloading the
        whole job keeps the event loop responsive for WebSocket clients.
        """
        return await asyncio.to_thread(self._run_once_sync)

    def _run_once_sync(self) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        tickers = self.settings.scheduled_research_ticker_list
        if not tickers:
            return results
        with session_scope() as session:
            market_data = MarketDataService(
                provider=YahooFinanceProvider(), session=session
            )
            narrator = ResearchNarrator(
                self.settings.openai_api_key, self.settings.openai_model
            )
            research = ResearchAgent(market_data=market_data, narrator=narrator)
            trading = TradingAgent(
                paper_trading=PaperTradingService(session), market_data=market_data
            )
            alerts = AlertService(session, settings=self.settings)
            for ticker in tickers:
                try:
                    report = research.run(ticker)
                except Exception as exc:
                    logger.warning("Scheduled research failed for %s: %s", ticker, exc)
                    alerts.create(
                        severity="WARNING",
                        category="scheduled_research",
                        message=f"Scheduled research failed for {ticker}: {exc}",
                        ticker=ticker,
                    )
                    results.append({"ticker": ticker, "status": "error", "message": str(exc)})
                    continue

                alerts.create(
                    severity="INFO",
                    category="scheduled_research",
                    message=(
                        f"Scheduled research for {ticker}: {report.signal.value} "
                        f"({report.decision.buy_votes} buy / "
                        f"{report.decision.sell_votes} sell / "
                        f"{report.decision.hold_votes} hold)."
                    ),
                    ticker=ticker,
                    payload=report.model_dump(mode="json"),
                )
                execution = None
                if self.settings.scheduled_research_execute and report.signal in {
                    TradeSignal.BUY,
                    TradeSignal.SELL,
                }:
                    key = (
                        f"sched-{datetime.now(timezone.utc):%Y%m%d%H%M}-"
                        f"{ticker}-{report.signal.value}"
                    )[:64]
                    try:
                        execution = trading.execute(report, idempotency_key=key)
                    except Exception as exc:
                        alerts.create(
                            severity="WARNING",
                            category="scheduled_execution",
                            message=f"Scheduled execution failed for {ticker}: {exc}",
                            ticker=ticker,
                        )
                        execution = {"status": "ERROR", "message": str(exc)}
                results.append(
                    {
                        "ticker": ticker,
                        "status": "ok",
                        "signal": report.signal.value,
                        "execution": execution,
                    }
                )
        return results
