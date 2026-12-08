"""Automatic trading engine.

Reads the multi-method analysis ensemble for each watchlist ticker and, when the
safety guards pass, places paper trades through the existing TradingAgent.
Every decision is recorded so the dashboard and the daily Telegram report can
show what the auto agent did and why.

The engine never touches real money: it uses the paper broker and honours a
dry-run mode that logs decisions without placing orders.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.agents.research_agent.schemas import ResearchReport
from app.agents.trading_agent.graph import TradingAgent
from app.analysis.service import AnalysisService
from app.strategies.base import TradeSignal
from app.strategies.strategy_engine import StrategyDecision


@dataclass
class AutoTraderDecision:
    ticker: str
    action: str  # BUY / SELL / HOLD
    confidence: float
    reason: str
    signal: str
    score: float
    dry_run: bool = False
    executed: bool = False
    order_id: int | None = None


class AutoTrader:
    """Execute the ensemble decision for a watchlist, guarded by safety limits."""

    def __init__(
        self,
        session,
        trading_agent: TradingAgent,
        analysis_service: AnalysisService,
        watchlist: list[str],
        *,
        dry_run: bool = True,
        kill_switch: bool = False,
        max_daily_trades: int = 5,
        cooldown_minutes: int = 60,
        max_positions: int = 10,
    ) -> None:
        self.session = session
        self.trading_agent = trading_agent
        self.analysis_service = analysis_service
        self.watchlist = [t.strip().upper() for t in watchlist]
        self.dry_run = dry_run
        self.kill_switch = kill_switch
        self.max_daily_trades = max_daily_trades
        self.cooldown_minutes = cooldown_minutes
        self.max_positions = max_positions
        self.enabled = True

        # Session-state guards (reset when the process restarts).
        self.daily_trade_count = 0
        self.last_trade_time: dict[str, datetime] = {}
        self.decisions: list[AutoTraderDecision] = []

    # ------------------------------------------------------------------ control
    def enable(self) -> None:
        self.enabled = True

    def disable(self) -> None:
        self.enabled = False

    def switch_kill(self, on: bool) -> None:
        self.kill_switch = on

    def status(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "kill_switch": self.kill_switch,
            "dry_run": self.dry_run,
            "watchlist": self.watchlist,
            "daily_trade_count": self.daily_trade_count,
            "max_daily_trades": self.max_daily_trades,
            "cooldown_minutes": self.cooldown_minutes,
            "max_positions": self.max_positions,
        }

    # ------------------------------------------------------------------ main cycle
    def run_cycle(self) -> dict[str, AutoTraderDecision]:
        decisions: dict[str, AutoTraderDecision] = {}
        for ticker in self.watchlist:
            decisions[ticker] = self._decide(ticker)
        self.decisions.extend(decisions.values())
        return decisions

    def _decide(self, ticker: str) -> AutoTraderDecision:
        if self.kill_switch:
            return AutoTraderDecision(
                ticker=ticker, action="HOLD", confidence=0.0, reason="kill_switch",
                signal="HOLD", score=0.0, dry_run=self.dry_run,
            )
        if not self.enabled:
            return AutoTraderDecision(
                ticker=ticker, action="HOLD", confidence=0.0, reason="disabled",
                signal="HOLD", score=0.0, dry_run=self.dry_run,
            )

        try:
            result = self.analysis_service.analyze_ticker(ticker)
        except Exception:  # noqa: BLE001 - one bad ticker must not break the cycle
            return AutoTraderDecision(
                ticker=ticker, action="HOLD", confidence=0.0, reason="analysis_error",
                signal="HOLD", score=0.0, dry_run=self.dry_run,
            )
        ensemble = result["ensemble"]
        signal = str(ensemble.get("signal", "HOLD")).upper()
        confidence = float(ensemble.get("confidence", 0.0))
        score = float(ensemble.get("score", 0.0))

        if signal not in ("BUY", "SELL"):
            return AutoTraderDecision(
                ticker=ticker, action="HOLD", confidence=confidence, reason="signal_hold",
                signal=signal, score=score, dry_run=self.dry_run,
            )

        positions = self._open_positions()
        already_positioned = ticker in positions

        if signal == "BUY":
            if already_positioned:
                return AutoTraderDecision(
                    ticker=ticker, action="HOLD", confidence=confidence,
                    reason="already_positioned", signal=signal, score=score,
                    dry_run=self.dry_run,
                )
            if self.daily_trade_count >= self.max_daily_trades:
                return AutoTraderDecision(
                    ticker=ticker, action="HOLD", confidence=confidence,
                    reason="max_daily_trades", signal=signal, score=score,
                    dry_run=self.dry_run,
                )
            if len(positions) >= self.max_positions:
                return AutoTraderDecision(
                    ticker=ticker, action="HOLD", confidence=confidence,
                    reason="max_positions", signal=signal, score=score,
                    dry_run=self.dry_run,
                )
            if self._in_cooldown(ticker):
                return AutoTraderDecision(
                    ticker=ticker, action="HOLD", confidence=confidence,
                    reason="cooldown", signal=signal, score=score, dry_run=self.dry_run,
                )
            return self._execute(ticker, "BUY", confidence, signal, score)

        # SELL: only if we hold the position
        if not already_positioned:
            return AutoTraderDecision(
                ticker=ticker, action="HOLD", confidence=confidence,
                reason="no_position", signal=signal, score=score, dry_run=self.dry_run,
            )
        return self._execute(ticker, "SELL", confidence, signal, score)

    def _execute(
        self, ticker: str, side: str, confidence: float, signal: str, score: float
    ) -> AutoTraderDecision:
        decision = AutoTraderDecision(
            ticker=ticker, action=side, confidence=confidence, reason="executed",
            signal=signal, score=score, dry_run=self.dry_run,
        )
        if self.dry_run:
            decision.executed = False
            return decision

        price = self._latest_price(ticker)
        report = self._build_report(ticker, side, price)
        try:
            result = self.trading_agent.execute(
                report,
                idempotency_key=f"auto:{side}:{ticker}:{datetime.now(timezone.utc).date()}",
                portfolio="default",
            )
            decision.executed = True
            decision.order_id = result.get("order_id")
            self.daily_trade_count += 1
            self.last_trade_time[ticker] = datetime.now(timezone.utc)
            self._record_alert(ticker, side, price, confidence)
        except Exception:  # noqa: BLE001 - one failed order must not stop the cycle
            decision.action = "HOLD"
            decision.reason = "execution_error"
        return decision

    # ------------------------------------------------------------------ helpers
    def _open_positions(self) -> set[str]:
        try:
            portfolio = self.trading_agent.get_portfolio("default")
            return {str(p["ticker"]).upper() for p in portfolio.get("positions", [])}
        except Exception:  # noqa: BLE001
            return set()

    def _in_cooldown(self, ticker: str) -> bool:
        last = self.last_trade_time.get(ticker)
        if last is None:
            return False
        return (datetime.now(timezone.utc) - last).total_seconds() < self.cooldown_minutes * 60

    def _latest_price(self, ticker: str) -> float:
        try:
            rows = self.trading_agent.market_data.get_latest(ticker, limit=1)
            return float(rows[0]["close"])
        except Exception:  # noqa: BLE001
            return 0.0

    def _build_report(self, ticker: str, side: str, price: float) -> ResearchReport:
        ts = TradeSignal.BUY if side == "BUY" else TradeSignal.SELL
        decision = StrategyDecision(
            signal=ts, strategies=[], buy_votes=1, sell_votes=0, hold_votes=0,
        )
        stop_loss = round(price * 0.95, 2) if price else None
        take_profit = round(price * 1.10, 2) if price else None
        return ResearchReport(
            ticker=ticker,
            generated_at=datetime.now(timezone.utc),
            latest_price=price,
            observations=0,
            indicators={},
            decision=decision,
            signal=ts,
            proposed_stop_loss=stop_loss,
            proposed_take_profit=take_profit,
            interpretation="auto-trade execution",
            interpretation_source="deterministic",
            data_issues=[],
            limitations=["Auto-trade: placed without full risk re-validation."],
        )

    def _record_alert(self, ticker: str, side: str, price: float, confidence: float) -> None:
        if self.session is None:
            return
        try:
            from app.alerts.service import AlertService
            AlertService(self.session).create(
                severity="INFO",
                category="auto_trading",
                message=f"Auto {side} {ticker} at {price:.2f} (confidence {confidence:.0%})",
                ticker=ticker,
                payload={"side": side, "price": price, "confidence": confidence},
            )
            self.session.commit()
        except Exception:  # noqa: BLE001
            pass
