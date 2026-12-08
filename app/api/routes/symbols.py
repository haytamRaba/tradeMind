"""Endpoints for the persisted ticker-symbol catalog.

The Streamlit frontend no longer asks users to type a symbol.  It calls these
endpoints and renders a searchable selectbox populated from the database.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.schemas.symbols import SymbolItem, SymbolListResponse, SymbolSyncResponse
from app.config import get_settings
from app.database.repositories import StockRepository
from app.database.session import get_db
from app.market_data.symbols import catalog_size, seed_symbol_catalog

router = APIRouter()
settings = get_settings()


@router.get("/symbols", response_model=SymbolListResponse, tags=["symbols"])
def list_symbols(
    q: Annotated[str | None, Query(description="Filter by symbol or company name")] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 500,
    session: Session = Depends(get_db),
) -> dict:
    """Return every known symbol, optionally filtered by a search string.

    On first use the bundled catalog is persisted into the ``stocks`` table so
    that the selector is populated immediately.  Symbols fetched later from the
    market-data provider are automatically included as well.
    """
    repository = StockRepository(session)
    if settings.symbol_catalog_autoseed and repository.count() < catalog_size():
        seed_symbol_catalog(session)
    rows = repository.search(q, limit=limit)
    return {
        "count": len(rows),
        "symbols": [
            {
                "symbol": row.symbol,
                "name": row.name or row.symbol,
                "exchange": row.exchange or "UNKNOWN",
                "sector": row.sector or "UNKNOWN",
            }
            for row in rows
        ],
        "source": "stocks+catalog",
    }


@router.post("/symbols/sync", response_model=SymbolSyncResponse, tags=["symbols"])
def sync_symbols(session: Session = Depends(get_db)) -> dict:
    """Explicitly seed/refresh the bundled symbol catalog."""
    inserted = seed_symbol_catalog(session)
    total = StockRepository(session).count()
    return {
        "inserted": inserted,
        "total": total,
        "catalog_size": catalog_size(),
    }
