"""Currency conversion and bounded per-demo risk settings."""

from decimal import Decimal
from math import isfinite
from typing import Any

from app.api.schemas.demo import DemoPolicy
from app.config import Settings
from app.risk.limits import RiskLimits


def usd_mad_rate(provider: Any) -> Decimal:
    """Return MAD per USD using the Yahoo Finance USDMAD=X quote."""
    latest = provider.fetch_latest("USDMAD=X")
    rate = Decimal(str(latest["close"]))
    if not rate.is_finite() or rate <= 0:
        raise ValueError("USD/MAD quote is unavailable or invalid")
    return rate


def demo_risk_limits(policy: DemoPolicy, settings: Settings) -> RiskLimits:
    """Apply the stricter of user demo limits and server-wide risk ceilings."""
    configured = RiskLimits.from_settings(settings)
    return RiskLimits(
        risk_per_trade=min(Decimal(str(policy.risk_per_trade_pct)), configured.risk_per_trade),
        max_position_exposure=min(Decimal(str(policy.max_position_pct)), configured.max_position_exposure),
        max_portfolio_exposure=min(
            Decimal(str(policy.max_portfolio_exposure_pct)), configured.max_portfolio_exposure
        ),
        max_daily_loss=min(Decimal(str(policy.max_daily_loss_pct)), configured.max_daily_loss),
        max_open_positions=min(policy.max_open_positions, configured.max_open_positions),
        max_correlation=configured.max_correlation,
    )


def mad(value: float | Decimal, rate: Decimal) -> Decimal:
    """Convert a USD-denominated amount into Moroccan dirhams."""
    amount = Decimal(str(value))
    if not amount.is_finite() or not rate.is_finite() or rate <= 0:
        raise ValueError("A finite amount and positive USD/MAD rate are required")
    converted = amount * rate
    if not isfinite(float(converted)):
        raise ValueError("Converted MAD amount is outside the supported range")
    return converted
