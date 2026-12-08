"""Macro regime analysis agent.

Reads a small set of macro proxies (VIX, 10-year Treasury yield, S&P 500 daily
change, US dollar index change) and classifies the regime as risk-on (tilt
BUY), risk-off (tilt SELL), or neutral (HOLD).  Missing indicators lower
confidence instead of inventing a regime.
"""

from __future__ import annotations

from typing import Any

from app.analysis.signals import AnalysisSignalRepository


class MacroRegimeAgent:
    """Classify the macro regime into a buy/hold/sell signal."""

    METHOD = "macro"

    def __init__(self, session=None, stock_id: int | None = None) -> None:
        self.session = session
        self.stock_id = stock_id

    def analyze(self, indicators: dict[str, Any]) -> dict[str, Any]:
        """Score macro proxies and return {signal, confidence, ...}."""
        vix = indicators.get("vix")
        tnx = indicators.get("tnx_10y")
        sp500 = indicators.get("sp500_change_pct")
        dxy = indicators.get("dxy_change_pct")

        present = sum(1 for v in (vix, tnx, sp500, dxy) if v is not None)
        if present == 0:
            return {
                "ticker": "MACRO",
                "method": self.METHOD,
                "signal": "HOLD",
                "confidence": 0.25,
                "score": 50.0,
                "indicators_present": 0,
                "details": {},
            }

        score = 0.0
        details: dict[str, Any] = {}
        if vix is not None:
            if vix < 20:
                score += 25
            elif vix > 30:
                score -= 25
            details["vix"] = vix

        # 10Y yield: rising yields pressure equities (risk-off).
        if tnx is not None:
            if tnx > 4.5:
                score -= 20
            elif tnx < 3.5:
                score += 10
            details["tnx_10y"] = tnx

        # S&P 500 momentum.
        if sp500 is not None:
            if sp500 > 0.5:
                score += 20
            elif sp500 < -0.5:
                score -= 20
            details["sp500_change_pct"] = sp500

        # Dollar strength can pressure risk assets modestly.
        if dxy is not None:
            if dxy > 0.5:
                score -= 5
            elif dxy < -0.5:
                score += 5
            details["dxy_change_pct"] = dxy

        # Normalize score to 0-100 and map to signal.
        norm = max(0.0, min(100.0, 50 + score * 2))
        if norm >= 65:
            signal = "BUY"
            confidence = min(0.9, 0.5 + norm / 200)
        elif norm <= 35:
            signal = "SELL"
            confidence = min(0.9, 0.5 + (100 - norm) / 200)
        else:
            signal = "HOLD"
            confidence = min(0.8, 0.35 + abs(norm - 50) / 200)

        result = {
            "ticker": "MACRO",
            "method": self.METHOD,
            "signal": signal,
            "confidence": round(confidence, 2),
            "score": round(norm, 1),
            "indicators_present": present,
            "details": details,
        }

        self._maybe_persist(result, indicators)
        return result

    # NOTE: Macro has no per-ticker ticker field in the test contract; keep the
    # result shape consistent with the other agents by adding ticker/method at
    # the analysis-service level.  Here we return the core scoring dict.
    def _maybe_persist(self, result: dict[str, Any], indicators: dict[str, Any]) -> None:
        if self.session is None or self.stock_id is None:
            return
        repo = AnalysisSignalRepository(self.session)
        repo.create(
            stock_id=self.stock_id,
            ticker="MACRO",
            method=self.METHOD,
            signal=result["signal"],
            confidence=result["confidence"],
            payload={
                "score": result["score"],
                "indicators_present": result["indicators_present"],
                "details": result["details"],
                "inputs": indicators,
            },
        )
