"""Analysis ensemble aggregator.

Combines the latest signal from each analysis method (technical, fundamental,
sentiment, macro, ml, orderflow) into a single weighted BUY / HOLD / SELL
decision with a confidence score.  Weights sum to 1.0 and reflect how
predictive each method has historically been.
"""

from __future__ import annotations

from typing import Any

_SIGNAL_VALUE = {"BUY": 1.0, "HOLD": 0.0, "SELL": -1.0}

# Weights must sum to 1.0.  Technical and fundamental carry the most weight;
# macro, sentiment and ML are contextual; order-flow is a short-term tiebreaker.
WEIGHTS = {
    "technical": 0.25,
    "fundamental": 0.20,
    "sentiment": 0.15,
    "macro": 0.15,
    "ml": 0.15,
    "orderflow": 0.10,
}

BUY_THRESHOLD = 0.15
SELL_THRESHOLD = -0.15


class EnsembleAnalyzer:
    """Aggregate per-method signals into the final trading decision."""

    def __init__(self, weights: dict[str, float] | None = None) -> None:
        self.weights = dict(weights) if weights else dict(WEIGHTS)

    def aggregate(
        self, ticker: str, signals: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Return {ticker, signal, confidence, score, method_votes}."""
        ticker = str(ticker).strip().upper()
        votes: dict[str, dict[str, Any]] = {}
        weighted_score = 0.0
        total_weight = 0.0

        for sig in signals:
            method = str(sig.get("method", "")).lower()
            signal = str(sig.get("signal", "HOLD")).upper()
            confidence = float(sig.get("confidence") or 0.5)
            weight = self.weights.get(method, 0.0)
            if weight <= 0:
                continue
            votes[method] = {
                "signal": signal,
                "confidence": confidence,
                "weight": weight,
            }
            weighted_score += _SIGNAL_VALUE.get(signal, 0.0) * weight * confidence
            total_weight += weight

        if total_weight <= 0:
            return {
                "ticker": ticker,
                "signal": "HOLD",
                "confidence": 0.0,
                "score": 0.0,
                "method_votes": {},
            }

        normalized = weighted_score / total_weight
        if normalized > BUY_THRESHOLD:
            signal = "BUY"
        elif normalized < SELL_THRESHOLD:
            signal = "SELL"
        else:
            signal = "HOLD"

        # Confidence rises with decision strength and with method agreement.
        strength = min(1.0, abs(normalized))
        agreeing = sum(
            1
            for v in votes.values()
            if (signal == "BUY" and v["signal"] == "BUY")
            or (signal == "SELL" and v["signal"] == "SELL")
            or (signal == "HOLD" and v["signal"] == "HOLD")
        )
        agreement = agreeing / max(1, len(votes))
        confidence = min(0.95, max(0.3, 0.5 * strength + 0.5 * agreement))

        return {
            "ticker": ticker,
            "signal": signal,
            "confidence": round(confidence, 2),
            "score": round(normalized, 3),
            "method_votes": votes,
        }
