"""Deterministic backtest-engine and optimizer tests."""

from unittest.mock import Mock

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_market_data_service
from app.backtesting.engine import (
    BacktestConfig,
    generate_signals,
    prepare_frame,
    run_backtest,
)
from app.backtesting.optimizer import optimize_strategy
from app.main import app

client = TestClient(app)


def make_bars(count: int = 180) -> list[dict]:
    timestamps = pd.date_range("2024-01-01", periods=count, freq="D", tz="UTC")
    bars = []
    for index, timestamp in enumerate(timestamps):
        close = 100.0 + index * 0.6
        bars.append(
            {
                "timestamp": timestamp.isoformat(),
                "open": close - 0.4,
                "high": close + 1.2,
                "low": close - 1.2,
                "close": close,
                "volume": 100_000 + index * 500,
            }
        )
    return bars


def test_prepare_frame_sorts_and_rejects_invalid_input():
    bars = make_bars(5)[::-1]
    frame = prepare_frame(bars)

    assert frame["timestamp"].is_monotonic_increasing
    assert len(frame) == 5

    with pytest.raises(ValueError):
        prepare_frame([])
    with pytest.raises(ValueError):
        prepare_frame([{"timestamp": "2025-01-01T00:00:00+00:00"}])


def test_backtest_produces_a_complete_deterministic_result():
    bars = make_bars()
    config = BacktestConfig(initial_cash=50_000.0, risk_per_trade=0.01)

    first = run_backtest(
        bars, strategy="moving_average_crossover", config=config
    )
    second = run_backtest(
        bars, strategy="moving_average_crossover", config=config
    )

    assert first.to_dict() == second.to_dict()
    assert len(first.equity_curve) == len(bars)
    assert first.total_trades >= 1
    assert first.final_equity > 0
    assert first.max_drawdown_pct <= 0
    assert first.exposure_pct > 0
    assert first.buy_and_hold_return_pct > 0
    assert first.total_return_pct == pytest.approx(
        (first.final_equity / 50_000 - 1) * 100, abs=0.01
    )
    for point in first.equity_curve:
        assert point["equity"] == pytest.approx(
            point["cash"] + point["position_value"], abs=0.01
        )
    for trade in first.trades:
        assert trade["exit_reason"] in {"signal", "stop_loss", "take_profit", "end_of_data"}
        assert trade["quantity"] > 0


def test_unknown_strategy_is_rejected():
    with pytest.raises(ValueError, match="Unknown strategy"):
        generate_signals(prepare_frame(make_bars(30)), "does_not_exist")


def test_optimizer_ranks_small_grid_and_returns_best():
    result = optimize_strategy(
        make_bars(),
        method="moving_average",
        config=BacktestConfig(initial_cash=25_000.0),
        top_n=3,
        fast_windows=(5, 10),
        slow_windows=(20, 30),
    )

    assert result["method"] == "moving_average"
    assert result["evaluated"] == 4
    assert 1 <= len(result["results"]) <= 3
    assert result["best"] == result["results"][0]
    assert result["best"]["parameters"]["fast_window"] < result["best"]["parameters"]["slow_window"]
    returns = [item["total_return_pct"] for item in result["results"]]
    assert returns == sorted(returns, reverse=True)


def test_rsi_optimizer_returns_rsi_parameters():
    result = optimize_strategy(
        make_bars(),
        method="rsi",
        top_n=2,
        rsi_periods=(7,),
        oversold_levels=(30,),
        overbought_levels=(70,),
    )

    assert result["evaluated"] == 1
    assert result["best"]["parameters"] == {
        "rsi_period": 7,
        "oversold": 30.0,
        "overbought": 70.0,
    }


def test_backtest_api_serializes_the_engine_result():
    service = Mock()
    service.fetch_and_store.return_value = {
        "ticker": "MSFT",
        "data": make_bars(120),
    }
    app.dependency_overrides[get_market_data_service] = lambda: service
    try:
        response = client.get(
            "/api/v1/backtests/MSFT?"
            "period=6mo&interval=1d&strategy=moving_average_crossover"
        )
        assert response.status_code == 200
        body = response.json()
        assert body["ticker"] == "MSFT"
        assert body["strategy"] == "moving_average_crossover"
        assert len(body["equity_curve"]) == 120
        assert body["total_trades"] == len(body["trades"])
        assert body["initial_cash"] == 100_000.0

        invalid = client.get("/api/v1/backtests/MSFT?strategy=not_a_strategy")
        assert invalid.status_code == 422
    finally:
        app.dependency_overrides.pop(get_market_data_service, None)
