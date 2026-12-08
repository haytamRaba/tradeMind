"""Order-flow / volume analysis agent.

Uses VWAP, relative volume, and close-to-VWAP positioning to read intraday
buying/selling pressure.  Price above VWAP with above-average volume signals
accumulation (tilt BUY); price below VWAP with above-average volume signals
distribution (tilt SELL); otherwise HOLD.
"""

from __future__ import annotations

from typing import Any

from app.analysis.signals import AnalysisSignalRepository


class OrderFlowAgent:
    """Read volume / VWAP pressure into a buy/hold/sell signal."""

    METHOD = "orderflow"
    MIN_BARS = 10

    def __init__(self, session=None, stock_id: int | None = None) -> None:
        self.session = session
        self.stock_id = stock_id

    def analyze(self, bars: list[dict]) -> dict[str, Any]:
        """Score VWAP/volume pressure and return {ticker, method, signal, confidence, ...}."""
        result = self._score(bars)
        self._maybe_persist(result, bars)
        return result

    def _score(self, bars: list[dict]) -> dict[str, Any]:
        if len(bars) < self.MIN_BARS:
            return {
                "ticker": "ORDERFLOW",
                "method": self.METHOD,
                "signal": "HOLD",
                "confidence": 0.25,
                "score": 50.0,
                "details": {"reason": "insufficient_history"},
            }

        closes = [float(b["close"]) for b in bars]
        volumes = [float(b.get("volume", 0)) for b in bars]
        typical = [
            (float(b.get("high", c)) + float(b.get("low", c)) + c) / 3 for c, b in zip(closes, bars)
        ]

        # VWAP = sum(typical * volume) / sum(volume)
        vol_sum = sum(volumes)
        vwap = sum(t * v for t, v in zip(typical, volumes)) / vol_sum if vol_sum else closes[-1]
        avg_volume = sum(volumes) / len(volumes)

        last_close = closes[-1]
        last_volume = volumes[-1]

        close_vs_vwap = (last_close - vwap) / vwap if vwap else 0.0
        vol_vs_avg = last_volume / avg_volume if avg_volume else 1.0

        score = 50.0
        details: dict[str, Any] = {
            "vwap": round(vwap, 2),
            "close": round(last_close, 2),
            "close_vs_vwap_pct": round(close_vs_vwap * 100, 2),
            "volume_vs_avg": round(vol_vs_avg, 2),
        }

        high_volume = vol_vs_avg >= 1.2
        if close_vs_vwap > 0.01 and high_volume:
            score += 25  # accumulation
        elif close_vs_vwap < -0.01 and high_volume:
            score -= 25  # distribution
        elif close_vs_vwap > 0.01:
            score += 10
        elif close_vs_vwap < -0.01:
            score -= 10

        norm = max(0.0, min(100.0, score))
        if norm >= 65:
            signal = "BUY"
            confidence = min(0.9, 0.5 + norm / 200)
        elif norm <= 35:
            signal = "SELL"
            confidence = min(0.9, 0.5 + (100 - norm) / 200)
        else:
            signal = "HOLD"
            confidence = min(0.8, 0.35 + abs(norm - 50) / 200)

        return {
            "ticker": "ORDERFLOW",
            "method": self.METHOD,
            "signal": signal,
            "confidence": round(confidence, 2),
            "score": round(norm, 1),
            "details": details,
        }

    def _maybe_persist(self, result: dict[str, Any], bars: list[dict]) -> None:
        if self.session is None or self.stock_id is None:
            return
        repo = AnalysisSignalRepository(self.session)
        repo.create(
            stock_id=self.stock_id,
            ticker=result["ticker"],
            method=result["method"],
            signal=result["signal"],
            confidence=result["confidence"],
            payload={
                "score": result["score"],
                "details": result["details"],
                "bars_used": len(bars),
            },
        )
