"""Persistence for per-method analysis signals in the analysis_signals table.

Each row records how one analysis method (technical, fundamental, sentiment,
macro, ml, order_flow) voted on one ticker at one point in time.  The ensemble
aggregator reads the latest rows per ticker/method and produces the final
BUY / HOLD / SELL decision.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from app.database.models import AnalysisSignal, Stock
from app.database.session import Session


class AnalysisSignalRepository:
    """CRUD + latest-query helpers for ``analysis_signals``."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def create(
        self,
        *,
        stock_id: int,
        ticker: str,
        method: str,
        signal: str,
        confidence: float | None = None,
        price_at_signal: float | None = None,
        generated_at: datetime | None = None,
        payload: dict[str, Any] | None = None,
    ) -> AnalysisSignal:
        import json

        row = AnalysisSignal(
            stock_id=stock_id,
            ticker=ticker.upper(),
            method=method.lower(),
            signal=signal.upper(),
            confidence=confidence,
            price_at_signal=price_at_signal,
            generated_at=generated_at or datetime.now(timezone.utc),
            payload=json.dumps(payload, default=str) if payload else None,
        )
        self.session.add(row)
        self.session.flush()
        return row

    def list_for_ticker(
        self, ticker: str, *, limit: int = 50
    ) -> list[dict[str, Any]]:
        stmt = (
            select(AnalysisSignal)
            .where(AnalysisSignal.ticker == ticker.upper())
            .order_by(AnalysisSignal.generated_at.desc())
            .limit(limit)
        )
        return [self._serialize(row) for row in self.session.scalars(stmt)]

    def latest_per_method(self, ticker: str) -> list[dict[str, Any]]:
        """Return the most recent signal for each method on a ticker."""
        stmt = select(AnalysisSignal).where(AnalysisSignal.ticker == ticker.upper())
        rows = self.session.scalars(stmt).all()
        latest: dict[str, AnalysisSignal] = {}
        for row in rows:
            current = latest.get(row.method)
            if current is None or row.generated_at > current.generated_at:
                latest[row.method] = row
        return [self._serialize(row) for row in latest.values()]

    @staticmethod
    def _serialize(row: AnalysisSignal) -> dict[str, Any]:
        payload: Any = None
        if row.payload:
            try:
                import json

                payload = json.loads(row.payload)
            except ValueError:
                payload = row.payload
        return {
            "id": row.id,
            "stock_id": row.stock_id,
            "ticker": row.ticker,
            "method": row.method,
            "signal": row.signal,
            "confidence": row.confidence,
            "price_at_signal": row.price_at_signal,
            "generated_at": row.generated_at.isoformat() if row.generated_at else None,
            "payload": payload,
        }
