"""Request and response schemas for the multi-method analysis endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class AnalysisSignalItem(BaseModel):
    ticker: str
    method: str
    signal: str
    confidence: float
    details: dict[str, Any] = Field(default_factory=dict)


class AnalysisEnsembleResponse(BaseModel):
    ticker: str
    signal: str
    confidence: float
    score: float
    method_votes: dict[str, Any] = Field(default_factory=dict)


class AnalysisResponse(BaseModel):
    ticker: str
    ensemble: AnalysisEnsembleResponse
    signals: list[AnalysisSignalItem]


class AnalysisScanRequest(BaseModel):
    tickers: list[str] = Field(min_length=1, max_length=50)


class AnalysisScanItem(BaseModel):
    ticker: str
    signal: str
    confidence: float
    score: float


class AnalysisScanResponse(BaseModel):
    results: list[AnalysisScanItem]
