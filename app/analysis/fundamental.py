"""Fundamental analysis agent.

Scores a ticker from its Yahoo Finance fundamentals (P/E, profit margin,
revenue growth, debt/equity, ROE, analyst recommendation) into a deterministic
BUY / HOLD / SELL signal with a 0-1 confidence.  Missing fields are reported
instead of invented, and missing data lowers confidence rather than faking a
strong opinion.
"""

from __future__ import annotations

from typing import Any

from app.analysis.signals import AnalysisSignalRepository


class FundamentalAnalysisAgent:
    """Turn fundamental metrics into a buy/hold/sell signal."""

    METHOD = "fundamental"

    def __init__(
        self,
        session=None,
        stock_id: int | None = None,
        provider=None,
    ) -> None:
        self.session = session
        self.stock_id = stock_id
        self.provider = provider

    # ------------------------------------------------------------------ scoring
    def analyze(self, fundamentals: dict[str, Any]) -> dict[str, Any]:
        """Score fundamentals and return {ticker, method, signal, confidence, ...}."""
        ticker = str(fundamentals.get("ticker", "")).upper()
        score, details, present = self._score(fundamentals)

        if present < 2:
            signal = "HOLD"
            confidence = 0.25
        elif score >= 75:
            signal = "BUY"
            confidence = min(0.95, 0.55 + score / 200)
        elif score >= 40:
            signal = "HOLD"
            confidence = min(0.8, 0.4 + score / 200)
        else:
            signal = "SELL"
            confidence = min(0.9, 0.55 - score / 200)

        result = {
            "ticker": ticker,
            "method": self.METHOD,
            "signal": signal,
            "confidence": round(confidence, 2),
            "score": score,
            "metrics_present": present,
            "details": details,
        }

        self._maybe_persist(result, fundamentals)
        return result

    def _score(self, f: dict[str, Any]) -> tuple[float, dict[str, Any], int]:
        present = 0
        components: dict[str, float] = {}
        details: dict[str, Any] = {}

        # P/E (lower better, must be > 0)
        pe = f.get("trailing_pe") or f.get("forward_pe")
        if pe is not None and pe > 0:
            present += 1
            pe_score = max(0.0, min(100.0, 100 - (pe - 10) * 4))
            components["pe"] = pe_score
            details["trailing_pe"] = pe

        # Profit margin (higher better)
        margin = f.get("profit_margin")
        if margin is not None:
            present += 1
            margin_score = max(0.0, min(100.0, (margin + 0.10) * 250))
            components["profit_margin"] = margin_score
            details["profit_margin"] = margin

        # Revenue growth (higher better)
        rev_growth = f.get("revenue_growth")
        if rev_growth is not None:
            present += 1
            rev_score = max(0.0, min(100.0, (rev_growth + 0.10) * 250))
            components["revenue_growth"] = rev_score
            details["revenue_growth"] = rev_growth

        # Earnings growth (higher better)
        earn_growth = f.get("earnings_growth")
        if earn_growth is not None:
            present += 1
            earn_score = max(0.0, min(100.0, (earn_growth + 0.10) * 250))
            components["earnings_growth"] = earn_score
            details["earnings_growth"] = earn_growth

        # Debt/equity (lower better)
        de = f.get("debt_to_equity")
        if de is not None and de >= 0:
            present += 1
            de_score = max(0.0, min(100.0, 100 - de * 20))
            components["debt_to_equity"] = de_score
            details["debt_to_equity"] = de

        # ROE (higher better)
        roe = f.get("return_on_equity")
        if roe is not None:
            present += 1
            roe_score = max(0.0, min(100.0, (roe + 0.05) * 200))
            components["return_on_equity"] = roe_score
            details["return_on_equity"] = roe

        # Analyst recommendation tilt
        rec = str(f.get("recommendation_key", "")).lower()
        rec_score = {"strong_buy": 20, "buy": 15, "hold": 5, "sell": -15, "strong_sell": -25}.get(rec, 0)

        score = sum(components.values()) / max(1, len(components)) if components else 0.0
        score = max(0.0, min(100.0, score + rec_score))
        details["recommendation_key"] = rec
        details["components"] = components
        return score, details, present

    # ------------------------------------------------------------------ persistence
    def _maybe_persist(self, result: dict[str, Any], fundamentals: dict[str, Any]) -> None:
        if self.session is None or self.stock_id is None:
            return
        repo = AnalysisSignalRepository(self.session)
        repo.create(
            stock_id=self.stock_id,
            ticker=result["ticker"],
            method=result["method"],
            signal=result["signal"],
            confidence=result["confidence"],
            price_at_signal=fundamentals.get("current_price"),
            payload={
                "score": result["score"],
                "metrics_present": result["metrics_present"],
                "details": result["details"],
            },
        )
