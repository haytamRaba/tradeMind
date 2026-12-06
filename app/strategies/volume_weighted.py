"""Volume-weighted price and participation strategy."""

from app.strategies.base import Strategy, StrategyResult, TradeSignal


class VolumeWeightedStrategy(Strategy):
    """Trade only when price and volume confirm the same direction.

    A BUY needs price above the 20-bar VWAP, above-average volume, and rising
    On-Balance Volume.  A SELL is the mirror image.  Quiet or conflicting bars
    produce HOLD instead of a low-conviction signal.
    """

    name = "volume_weighted"

    def evaluate(self, latest_price: float, indicators: dict[str, float | None]) -> StrategyResult:
        vwap = indicators.get("vwap_20")
        volume_ratio = indicators.get("volume_ratio")
        obv_slope = indicators.get("obv_slope_20")
        if vwap is None or volume_ratio is None or obv_slope is None:
            return StrategyResult(strategy=self.name, signal=TradeSignal.INSUFFICIENT_DATA)

        evidence = [
            f"Close={latest_price:.4f}",
            f"VWAP(20)={vwap:.4f}",
            f"Volume ratio={volume_ratio:.2f}x",
            f"OBV slope(20)={obv_slope:,.0f}",
        ]
        participation = volume_ratio >= 1.2
        if latest_price > vwap and participation and obv_slope > 0:
            signal = TradeSignal.BUY
        elif latest_price < vwap and participation and obv_slope < 0:
            signal = TradeSignal.SELL
        else:
            signal = TradeSignal.HOLD
        return StrategyResult(strategy=self.name, signal=signal, evidence=evidence)
