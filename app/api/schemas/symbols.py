"""Schemas for the persisted symbol catalog."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SymbolItem(BaseModel):
    symbol: str
    name: str
    exchange: str
    sector: str


class SymbolListResponse(BaseModel):
    count: int = Field(ge=0)
    symbols: list[SymbolItem]
    source: str = "stocks+catalog"


class SymbolSyncResponse(BaseModel):
    inserted: int = Field(ge=0)
    total: int = Field(ge=0)
    catalog_size: int = Field(ge=0)
