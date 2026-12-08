"""Multi-method analysis endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.service import AnalysisService
from app.analysis.signals import AnalysisSignalRepository
from app.api.dependencies import get_analysis_service
from app.api.schemas.analysis import (
    AnalysisEnsembleResponse,
    AnalysisResponse,
    AnalysisScanResponse,
    AnalysisScanItem,
    AnalysisSignalItem,
)
from app.database.models import AnalysisSignal
from app.database.session import get_db

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.get("/signals", tags=["analysis"])
def list_recent_signals(
    ticker: Annotated[str | None, Query(description="Filter by ticker symbol")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    session: Session = Depends(get_db),
) -> list[dict]:
    """List recently persisted per-method analysis signals."""
    repo = AnalysisSignalRepository(session)
    if ticker:
        return repo.list_for_ticker(ticker, limit=limit)
    stmt = (
        select(AnalysisSignal)
        .order_by(AnalysisSignal.generated_at.desc(), AnalysisSignal.id.desc())
        .limit(limit)
    )
    return [repo._serialize(row) for row in session.scalars(stmt)]


@router.get("/scan", response_model=AnalysisScanResponse, tags=["analysis"])
def scan_watchlist(
    watchlist: Annotated[str, Query(description="Comma-separated tickers")] = "MSFT,AAPL,NVDA",
    service: AnalysisService = Depends(get_analysis_service),
) -> AnalysisScanResponse:
    """Run the ensemble on each watchlist ticker, ranked by signal strength."""
    tickers = list(dict.fromkeys(t.strip().upper() for t in watchlist.split(",") if t.strip()))
    if not tickers:
        raise HTTPException(status_code=400, detail="Provide at least one ticker")
    if len(tickers) > 50:
        raise HTTPException(status_code=400, detail="Watchlist limited to 50 tickers")

    results: list[AnalysisScanItem] = []
    for ticker in tickers:
        try:
            result = service.analyze_ticker(ticker)
            ensemble = result["ensemble"]
            results.append(
                AnalysisScanItem(
                    ticker=ticker,
                    signal=ensemble["signal"],
                    confidence=ensemble["confidence"],
                    score=ensemble["score"],
                )
            )
        except Exception:  # noqa: BLE001 - one ticker must not break the scan
            results.append(
                AnalysisScanItem(
                    ticker=ticker,
                    signal="HOLD",
                    confidence=0.0,
                    score=0.0,
                )
            )

    # Rank: BUY first (by score desc), then HOLD, then SELL (by score asc).
    order = {"BUY": 0, "HOLD": 1, "SELL": 2}
    results.sort(
        key=lambda r: (order.get(r.signal, 9), -r.score if r.signal == "BUY" else r.score)
    )
    return AnalysisScanResponse(results=results)


@router.get("/{ticker}", response_model=AnalysisResponse, tags=["analysis"])
def analyze_ticker(
    ticker: str,
    service: AnalysisService = Depends(get_analysis_service),
) -> AnalysisResponse:
    """Run all analysis methods on a ticker and return the ensemble decision."""
    result = service.analyze_ticker(ticker)
    return AnalysisResponse(
        ticker=result["ticker"],
        ensemble=AnalysisEnsembleResponse(**result["ensemble"]),
        signals=[AnalysisSignalItem(**s) for s in result["signals"]],
    )
