"""Telegram notification endpoints."""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.alerts.service import AlertService
from app.api.dependencies import get_telegram_notifier, get_trading_agent
from app.api.schemas.telegram import (
    TelegramSendReportRequest,
    TelegramSendReportResponse,
    TelegramTestRequest,
    TelegramTestResponse,
)
from app.database.models import AnalysisSignal
from app.database.session import get_db
from app.notifications.daily_report import build_daily_report

router = APIRouter(prefix="/telegram", tags=["telegram"])


def _money(value: Decimal) -> str:
    return f"{value:,.2f}"


@router.post("/test", response_model=TelegramTestResponse, tags=["telegram"])
def telegram_test(
    request: TelegramTestRequest,
    notifier=Depends(get_telegram_notifier),
) -> TelegramTestResponse:
    """Send a test message to the configured Telegram chat."""
    if notifier is None:
        raise HTTPException(
            status_code=503,
            detail="Telegram notifier not configured. Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.",
        )
    ok = notifier.send_message(request.message)
    return TelegramTestResponse(
        ok=ok,
        message="Test message sent." if ok else "Failed to send test message.",
    )


@router.post("/send-report", response_model=TelegramSendReportResponse, tags=["telegram"])
def telegram_send_report(
    _request: TelegramSendReportRequest,
    portfolio: str = Query(default="default"),
    agent=Depends(get_trading_agent),
    notifier=Depends(get_telegram_notifier),
    session: Session = Depends(get_db),
) -> TelegramSendReportResponse:
    """Build the daily summary from live portfolio data and send it to Telegram."""
    if notifier is None:
        raise HTTPException(
            status_code=503,
            detail="Telegram notifier not configured. Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.",
        )

    snapshot = agent.get_portfolio(portfolio)
    positions = snapshot.get("positions", [])
    orders = agent.get_orders(limit=50, portfolio=portfolio)

    # Trades today = filled orders created today (best-effort: all recent fills).
    trades_today = [
        {
            "ticker": o.get("ticker", ""),
            "side": o.get("side", ""),
            "quantity": o.get("quantity", 0),
        }
        for o in orders
        if o.get("status") == "FILLED"
    ]

    alerts_count = len(AlertService(session).list_alerts(limit=1000))
    recent_signal_rows = list(
        session.scalars(
            select(AnalysisSignal)
            .order_by(AnalysisSignal.generated_at.desc(), AnalysisSignal.id.desc())
            .limit(20)
        )
    )
    seen_tickers: set[str] = set()
    signals: list[dict] = []
    for row in recent_signal_rows:
        if row.ticker in seen_tickers or row.ticker in {"MACRO", "ML", "ORDERFLOW"}:
            continue
        seen_tickers.add(row.ticker)
        signals.append(
            {
                "ticker": row.ticker,
                "signal": row.signal,
                "confidence": row.confidence or 0.0,
            }
        )

    report = build_daily_report(
        equity=Decimal(str(snapshot.get("equity", 0))),
        cash=Decimal(str(snapshot.get("cash", 0))),
        realized_pnl_today=Decimal(str(snapshot.get("realized_pnl_today", 0))),
        unrealized_pnl=Decimal(str(snapshot.get("unrealized_pnl", 0))),
        positions=positions,
        trades_today=trades_today,
        signals=signals,
        alerts_count=alerts_count,
    )

    ok = notifier.send_message(report)
    return TelegramSendReportResponse(
        ok=ok,
        message="Daily report sent." if ok else "Failed to send daily report.",
        report_preview=report[:200],
    )
