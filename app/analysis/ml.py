"""ML direction analysis agent.

A minimal, dependency-free (numpy only) logistic regression that learns the
next-day up/down direction from recent price/volume features and predicts the
most recent bar's direction.  Fixed seed and fixed iteration count make it
deterministic and reproducible; insufficient history yields HOLD instead of a
guess.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from app.analysis.signals import AnalysisSignalRepository


class MLDirectionAgent:
    """Predict next-day direction with a small logistic regression."""

    METHOD = "ml"
    MIN_BARS = 30

    def __init__(self, session=None, stock_id: int | None = None) -> None:
        self.session = session
        self.stock_id = stock_id

    def analyze(self, bars: list[dict]) -> dict[str, Any]:
        """Train on bar history and return {ticker, method, signal, confidence, ...}."""
        result = self._predict(bars)
        self._maybe_persist(result, bars)
        return result

    # ------------------------------------------------------------------ prediction
    def _predict(self, bars: list[dict]) -> dict[str, Any]:
        if len(bars) < self.MIN_BARS:
            return {
                "ticker": "ML",
                "method": self.METHOD,
                "signal": "HOLD",
                "confidence": 0.25,
                "score": 50.0,
                "details": {"reason": "insufficient_history"},
            }

        X, y = self._build_dataset(bars)
        if X.shape[0] < 10:
            return {
                "ticker": "ML",
                "method": self.METHOD,
                "signal": "HOLD",
                "confidence": 0.25,
                "score": 50.0,
                "details": {"reason": "insufficient_labeled_samples"},
            }

        w, b = self._train(X, y)
        last_x = X[-1]
        prob = float(self._sigmoid(float(np.dot(w, last_x)) + b))

        if prob > 0.6:
            signal = "BUY"
        elif prob < 0.4:
            signal = "SELL"
        else:
            signal = "HOLD"
        confidence = round(min(0.95, abs(prob - 0.5) * 2), 2)
        norm = round((prob * 100), 1)

        return {
            "ticker": "ML",
            "method": self.METHOD,
            "signal": signal,
            "confidence": confidence,
            "score": norm,
            "details": {"probability_up": round(prob, 3), "samples": int(X.shape[0])},
        }

    # ------------------------------------------------------------------ features
    @staticmethod
    def _build_dataset(bars: list[dict]):
        closes = np.array([float(b["close"]) for b in bars])
        volumes = np.array([float(b.get("volume", 1)) for b in bars])
        n = len(closes)

        rets1 = np.diff(closes) / closes[:-1]
        rets5 = np.array([closes[i] / closes[i - 5] - 1 if i >= 5 else 0.0 for i in range(n)])
        vol_ma5 = np.convolve(volumes, np.ones(5) / 5, mode="same")
        vol_ratio = volumes / np.maximum(vol_ma5, 1e-9)
        rsi = MLDirectionAgent._rsi(closes, 14)

        # Feature row i predicts direction from i to i+1, so we drop the last
        # bar (no future label).  rets1/rsi are already length n-1.
        X = np.column_stack([rets1, rets5[:-1], vol_ratio[:-1], rsi])
        y = (closes[1:] > closes[:-1]).astype(float)
        return X, y

    @staticmethod
    def _rsi(closes: np.ndarray, period: int = 14) -> np.ndarray:
        deltas = np.diff(closes)
        gains = np.where(deltas > 0, deltas, 0.0)
        losses = np.where(deltas < 0, -deltas, 0.0)
        avg_gain = np.convolve(gains, np.ones(period) / period, mode="same")
        avg_loss = np.convolve(losses, np.ones(period) / period, mode="same")
        rs = avg_gain / np.maximum(avg_loss, 1e-9)
        return 100 - 100 / (1 + rs)

    # ------------------------------------------------------------------ training
    @staticmethod
    def _sigmoid(z: float) -> float:
        return 1.0 / (1.0 + np.exp(-np.clip(z, -500, 500)))

    def _train(self, X: np.ndarray, y: np.ndarray):
        rng = np.random.default_rng(42)
        n_features = X.shape[1]
        w = rng.normal(0, 0.1, size=n_features)
        b = 0.0
        lr = 0.1
        X = np.nan_to_num(X)
        for _ in range(800):
            z = X.dot(w) + b
            p = self._sigmoid(z)
            grad_w = (X.T.dot(p - y)) / y.size + 0.01 * w
            grad_b = float((p - y).mean())
            w -= lr * grad_w
            b -= lr * grad_b
        return w, b

    # ------------------------------------------------------------------ persistence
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
