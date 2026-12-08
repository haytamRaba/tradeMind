"""Sentiment analysis agent.

Wraps the existing deterministic news-headline lexicon
(:func:`app.agents.news.sentiment.analyze_headlines`) and maps its BULLISH /
BEARISH / NEUTRAL signal to BUY / SELL / HOLD with a 0-1 confidence.  Missing
headlines produce HOLD with low confidence instead of a fabricated opinion.
"""

from __future__ import annotations

from typing import Any

from app.agents.news.sentiment import YahooNewsProvider, analyze_headlines
from app.analysis.signals import AnalysisSignalRepository


_SIGNAL_MAP = {"BULLISH": "BUY", "BEARISH": "SELL", "NEUTRAL": "HOLD"}


class SentimentAnalysisAgent:
    """Turn news headlines into a buy/hold/sell signal."""

    METHOD = "sentiment"

    def __init__(
        self,
        provider=None,
        session=None,
        stock_id: int | None = None,
    ) -> None:
        self.provider = provider or YahooNewsProvider()
        self.session = session
        self.stock_id = stock_id

    def analyze(self, ticker: str) -> dict[str, Any]:
        """Fetch headlines, score them, return {ticker, method, signal, confidence, ...}."""
        ticker = str(ticker).strip().upper()
        headlines = self.provider.fetch_news(ticker)
        report = analyze_headlines(ticker, headlines)

        signal = _SIGNAL_MAP[report.signal]
        confidence = round(float(report.confidence), 2)

        result = {
            "ticker": ticker,
            "method": self.METHOD,
            "signal": signal,
            "confidence": confidence,
            "analyzed": report.analyzed,
            "mean_score": report.mean_score,
            "positive": report.positive,
            "negative": report.negative,
            "neutral": report.neutral,
            "details": {
                "summary": report.summary,
                "headlines": [h.headline for h in report.headlines[:10]],
            },
        }

        self._maybe_persist(result)
        return result

    def _maybe_persist(self, result: dict[str, Any]) -> None:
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
                "analyzed": result["analyzed"],
                "mean_score": result["mean_score"],
                "details": result["details"],
            },
        )
