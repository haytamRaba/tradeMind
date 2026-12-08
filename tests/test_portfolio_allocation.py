"""Correlation, risk-parity, and rebalance-plan tests."""

import pandas as pd
import pytest

from app.portfolio.allocation import (
    annualized_volatility,
    equal_weights,
    rebalance_plan,
    risk_parity_weights,
)
from app.portfolio.correlation import correlation_matrix, max_pairwise_correlation


def bars_from_returns(returns: list[float]) -> list[dict]:
    timestamps = pd.date_range("2024-01-01", periods=len(returns), freq="D", tz="UTC")
    close = 100.0
    bars = []
    for timestamp, daily_return in zip(timestamps, returns):
        close *= 1 + daily_return
        bars.append(
            {
                "timestamp": timestamp.isoformat(),
                "open": close,
                "high": close * 1.01,
                "low": close * 0.99,
                "close": close,
                "volume": 100_000,
            }
        )
    return bars


def alternating(amplitude: float, count: int = 80) -> list[float]:
    return [amplitude if index % 2 == 0 else -amplitude for index in range(count)]


def test_correlation_matrix_is_symmetric_and_uses_returns():
    base = alternating(0.01)
    same = bars_from_returns(base)
    opposite = bars_from_returns([-value for value in base])

    matrix = correlation_matrix({"AAA": same, "BBB": same, "CCC": opposite})

    assert set(matrix) == {"AAA", "BBB", "CCC"}
    assert matrix["AAA"]["BBB"] == pytest.approx(1.0)
    assert matrix["AAA"]["CCC"] == pytest.approx(-1.0)
    assert matrix["BBB"]["AAA"] == matrix["AAA"]["BBB"]


def test_correlation_matrix_reports_missing_history_as_none():
    matrix = correlation_matrix(
        {
            "AAA": bars_from_returns(alternating(0.01, 80)),
            "BBB": bars_from_returns(alternating(0.01, 4)),
        },
        min_observations=20,
    )

    assert matrix["AAA"]["AAA"] == pytest.approx(1.0)
    assert matrix["AAA"]["BBB"] is None


def test_max_pairwise_correlation_finds_the_worst_offender():
    same = bars_from_returns(alternating(0.01))
    violation = max_pairwise_correlation(
        "AAA",
        ["BBB", "CCC"],
        {"AAA": same, "BBB": same, "CCC": bars_from_returns(alternating(0.01, 80))},
        threshold=0.8,
    )

    assert violation is not None
    assert violation["ticker"] in {"BBB", "CCC"}
    assert abs(violation["correlation"]) >= 0.8
    assert max_pairwise_correlation("AAA", [], {"AAA": same}, threshold=0.8) is None


def test_risk_parity_favors_the_lower_volatility_asset_and_sums_to_one():
    steady = bars_from_returns([0.001 if index % 2 == 0 else 0.002 for index in range(80)])
    volatile = bars_from_returns(alternating(0.04, 80))

    weights = risk_parity_weights({"STEADY": steady, "VOLATILE": volatile})

    assert sum(weights.values()) == pytest.approx(1.0)
    assert weights["STEADY"] > weights["VOLATILE"]
    assert annualized_volatility(volatile) > annualized_volatility(steady)


def test_risk_parity_falls_back_for_insufficient_history():
    weights = risk_parity_weights(
        {
            "GOOD": bars_from_returns(alternating(0.01, 80)),
            "SHORT": bars_from_returns([0.001, 0.002]),
        }
    )

    assert set(weights) == {"GOOD", "SHORT"}
    assert sum(weights.values()) == pytest.approx(1.0)


def test_equal_weights_deduplicates_and_normalizes():
    assert equal_weights(["msft", "MSFT", "aapl"]) == {
        "MSFT": 0.5,
        "AAPL": 0.5,
    }
    assert equal_weights([]) == {}


def test_rebalance_plan_sizes_buys_and_caps_sells():
    plan = rebalance_plan(
        positions=[
            {"ticker": "MSFT", "quantity": 10, "market_value": 1_000.0},
        ],
        target_weights={"MSFT": 0.05, "AAPL": 0.10},
        latest_prices={"MSFT": 100.0, "AAPL": 200.0},
        equity=10_000.0,
    )

    by_ticker = {item["ticker"]: item for item in plan}
    assert by_ticker["MSFT"]["side"] == "SELL"
    assert by_ticker["MSFT"]["quantity"] == 5
    assert by_ticker["AAPL"]["side"] == "BUY"
    assert by_ticker["AAPL"]["quantity"] == 5


def test_rebalance_plan_never_sells_more_than_owned_and_skips_unknown_prices():
    plan = rebalance_plan(
        positions=[{"ticker": "MSFT", "quantity": 2, "market_value": 200.0}],
        target_weights={"MSFT": 0.0, "UNKNOWN": 0.5},
        latest_prices={"MSFT": 100.0},
        equity=10_000.0,
    )

    assert [item["ticker"] for item in plan] == ["MSFT"]
    assert plan[0]["quantity"] == 2

    assert (
        rebalance_plan(
            positions=[],
            target_weights={"MSFT": 0.5},
            latest_prices={"MSFT": 100.0},
            equity=0.0,
        )
        == []
    )
