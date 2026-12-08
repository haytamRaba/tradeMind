"""Bollinger Bands mean-reversion strategy."""

from app.strategies.base import Strategy, StrategyResult, TradeSignal


class BollingerBandsStrategy(Strategy):
    name = "bollinger_bands"

    def evaluate(self, latest_price: float, indicators: dict[str, float | None]) -> StrategyResult:
        upper = indicators.get("bollinger_upper")
        lower = indicators.get("bollinger_lower")
        percent_b = indicators.get("bollinger_percent_b")
        if upper is None or lower is None or upper <= lower:
            return StrategyResult(strategy=self.name, signal=TradeSignal.INSUFFICIENT_DATA)

        if latest_price <= lower:
            signal = TradeSignal.BUY
        elif latest_price >= upper:
            signal = TradeSignal.SELL
        else:
            signal = TradeSignal.HOLD
        evidence = [
            f"Close={latest_price:.4f}",
            f"Lower band={lower:.4f}",
            f"Upper band={upper:.4f}",
        ]
        if percent_b is not None:
            evidence.append(f"%B={percent_b:.4f} (0=lower band, 1=upper band)")
        return StrategyResult(strategy=self.name, signal=signal, evidence=evidence)
