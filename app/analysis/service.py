"""Analysis service: runs every analysis method, stores signals, and ensembles
them into a single BUY / HOLD / SELL decision per ticker."""

from __future__ import annotations

from typing import Any

from app.agents.research_agent.graph import ResearchAgent
from app.analysis.ensemble import EnsembleAnalyzer
from app.analysis.fundamental import FundamentalAnalysisAgent
from app.analysis.macro import MacroRegimeAgent
from app.analysis.ml import MLDirectionAgent
from app.analysis.orderflow import OrderFlowAgent
from app.analysis.signals import AnalysisSignalRepository
from app.analysis.sentiment import SentimentAnalysisAgent
from app.database.repositories import StockRepository
from app.market_data.service import MarketDataService


class AnalysisService:
    """Orchestrate the multi-method analysis ensemble for one ticker."""

    def __init__(
        self,
        market_data: MarketDataService,
        research_agent: ResearchAgent,
        session=None,
    ) -> None:
        self.market_data = market_data
        self.research_agent = research_agent
        self.session = session
        self.ensemble = EnsembleAnalyzer()
        self._macro_cache: dict[str, Any] | None = None

    def _agents(self, stock_id: int | None) -> dict[str, Any]:
        return {
            "fundamental": FundamentalAnalysisAgent(self.session, stock_id),
            "sentiment": SentimentAnalysisAgent(
                session=self.session, stock_id=stock_id
            ),
            "macro": MacroRegimeAgent(self.session, stock_id),
            "ml": MLDirectionAgent(self.session, stock_id),
            "orderflow": OrderFlowAgent(self.session, stock_id),
        }

    # ------------------------------------------------------------------ entry point
    def analyze_ticker(self, ticker: str) -> dict[str, Any]:
        """Run all analysis methods, persist signals, and return the ensemble."""
        ticker = ticker.strip().upper()
        stock_id = self._resolve_stock_id(ticker)
        agents = self._agents(stock_id)
        signals: list[dict[str, Any]] = []

        # --- technical (research agent consensus)
        try:
            report = self.research_agent.run(ticker)
            tech_signal = self._map_trade_signal(report.signal)
            signals.append(
                {
                    "ticker": ticker,
                    "method": "technical",
                    "signal": tech_signal,
                    "confidence": 0.6,
                    "details": {
                        "buy_votes": report.decision.buy_votes,
                        "sell_votes": report.decision.sell_votes,
                        "hold_votes": report.decision.hold_votes,
                        "latest_price": report.latest_price,
                    },
                }
            )
        except Exception as exc:  # noqa: BLE001 - one method must not break the ensemble
            signals.append(
                {
                    "ticker": ticker,
                    "method": "technical",
                    "signal": "HOLD",
                    "confidence": 0.25,
                    "details": {"error": str(exc)},
                }
            )

        # --- fundamental
        signals.append(self._run_fundamental(ticker, agents["fundamental"]))
        # --- sentiment
        signals.append(self._run_sentiment(ticker, agents["sentiment"]))
        # --- macro (proxy indicators)
        signals.append(self._run_macro(agents["macro"]))
        # --- ML + order-flow (need historical bars)
        bars = self._fetch_bars(ticker)
        signals.append(self._run_ml(bars, agents["ml"]))
        signals.append(self._run_orderflow(bars, agents["orderflow"]))

        # --- ensemble
        ensemble = self.ensemble.aggregate(ticker, signals)

        return {
            "ticker": ticker,
            "ensemble": ensemble,
            "signals": signals,
        }

    # ------------------------------------------------------------------ method runners
    def _run_fundamental(self, ticker: str, agent) -> dict[str, Any]:
        try:
            fundamentals = self.market_data.provider.fetch_fundamentals(ticker)
            return agent.analyze(fundamentals)
        except Exception as exc:  # noqa: BLE001
            return {
                "ticker": ticker,
                "method": "fundamental",
                "signal": "HOLD",
                "confidence": 0.25,
                "details": {"error": str(exc)},
            }

    def _run_sentiment(self, ticker: str, agent) -> dict[str, Any]:
        try:
            return agent.analyze(ticker)
        except Exception as exc:  # noqa: BLE001
            return {
                "ticker": ticker,
                "method": "sentiment",
                "signal": "HOLD",
                "confidence": 0.25,
                "details": {"error": str(exc)},
            }

    def _run_macro(self, agent) -> dict[str, Any]:
        try:
            indicators = self._macro_indicators()
            return agent.analyze(indicators)
        except Exception as exc:  # noqa: BLE001
            return {
                "ticker": "MACRO",
                "method": "macro",
                "signal": "HOLD",
                "confidence": 0.25,
                "details": {"error": str(exc)},
            }

    def _run_ml(self, bars: list[dict], agent) -> dict[str, Any]:
        try:
            return agent.analyze(bars)
        except Exception as exc:  # noqa: BLE001
            return {
                "ticker": "ML",
                "method": "ml",
                "signal": "HOLD",
                "confidence": 0.25,
                "details": {"error": str(exc)},
            }

    def _run_orderflow(self, bars: list[dict], agent) -> dict[str, Any]:
        try:
            return agent.analyze(bars)
        except Exception as exc:  # noqa: BLE001
            return {
                "ticker": "ORDERFLOW",
                "method": "orderflow",
                "signal": "HOLD",
                "confidence": 0.25,
                "details": {"error": str(exc)},
            }

    # ------------------------------------------------------------------ helpers
    def _resolve_stock_id(self, ticker: str) -> int | None:
        if self.session is None:
            return None
        repo = StockRepository(self.session)
        stock = repo.get_by_symbol(ticker)
        if stock is None:
            stock = repo.create_or_get(
                symbol=ticker,
                name=ticker,
                exchange="UNKNOWN",
                sector="UNKNOWN",
                currency="USD",
                country="US",
            )
        return stock.id

    @staticmethod
    def _map_trade_signal(signal) -> str:
        name = str(getattr(signal, "value", signal)).upper()
        return {"BUY": "BUY", "SELL": "SELL", "HOLD": "HOLD"}.get(name, "HOLD")

    def _fetch_bars(self, ticker: str) -> list[dict]:
        try:
            rows = self.market_data.get_history(ticker)
            return [
                {
                    "open": r["open"],
                    "high": r["high"],
                    "low": r["low"],
                    "close": r["close"],
                    "volume": r.get("volume", 0),
                }
                for r in rows
            ]
        except Exception:  # noqa: BLE001
            return []

    def _macro_indicators(self) -> dict[str, Any]:
        """Proxy macro indicators from Yahoo tickers (VIX, ^TNX), cached per service."""
        if self._macro_cache is not None:
            return self._macro_cache
        indicators: dict[str, Any] = {}
        provider = self.market_data.provider
        try:
            vix = provider.fetch_latest("^VIX")
            indicators["vix"] = float(vix["close"])
        except Exception:  # noqa: BLE001
            indicators["vix"] = None
        try:
            tnx = provider.fetch_latest("^TNX")
            indicators["tnx_10y"] = float(tnx["close"])
        except Exception:  # noqa: BLE001
            indicators["tnx_10y"] = None
        indicators["sp500_change_pct"] = None
        indicators["dxy_change_pct"] = None
        self._macro_cache = indicators
        return indicators
