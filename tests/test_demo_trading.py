from decimal import Decimal

import pytest

from app.api.schemas.demo import DemoAgentRequest, DemoPolicy
from app.config import Settings
from app.demo_trading import demo_risk_limits, mad, usd_mad_rate


class FakeFXProvider:
    def fetch_latest(self, ticker: str) -> dict:
        assert ticker == "USDMAD=X"
        return {"close": 10.25}


def test_demo_defaults_to_ten_thousand_mad_and_normalizes_ticker():
    request = DemoAgentRequest(ticker=" msft ", request="Explain the trend")
    assert DemoPolicy().starting_balance_mad == 10_000
    assert request.ticker == "MSFT"
    assert request.mode == "teacher"


def test_usd_quote_is_converted_to_mad():
    rate = usd_mad_rate(FakeFXProvider())
    assert rate == Decimal("10.25")
    assert mad(Decimal("12.5"), rate) == Decimal("128.125")


def test_demo_risk_never_exceeds_server_limits():
    policy = DemoPolicy(
        risk_per_trade_pct=0.04,
        max_position_pct=0.4,
        max_portfolio_exposure_pct=0.8,
        max_daily_loss_pct=0.1,
        max_open_positions=15,
    )
    settings = Settings(
        max_risk_per_trade_pct=0.005,
        max_position_pct=0.08,
        max_portfolio_exposure_pct=0.3,
        max_daily_loss_pct=0.02,
        max_open_positions=4,
    )
    limits = demo_risk_limits(policy, settings)
    assert limits.risk_per_trade == Decimal("0.005")
    assert limits.max_position_exposure == Decimal("0.08")
    assert limits.max_portfolio_exposure == Decimal("0.3")
    assert limits.max_daily_loss == Decimal("0.02")
    assert limits.max_open_positions == 4


def test_demo_policy_rejects_unbounded_settings():
    with pytest.raises(ValueError):
        DemoPolicy(max_daily_loss_pct=0.5)
