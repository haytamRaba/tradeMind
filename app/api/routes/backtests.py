"""Strategy backtesting and parameter-optimization endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.dependencies import get_market_data_service
from app.api.routes.market_data import _raise_market_data_error
from app.api.schemas.backtesting import BacktestResponse, OptimizationResponse
from app.backtesting.engine import BacktestConfig, run_backtest
from app.backtesting.optimizer import optimize_strategy
from app.market_data.service import MarketDataService
from app.strategies.strategy_engine import STRATEGY_REGISTRY

router = APIRouter()

_VALID_STRATEGIES = ("consensus", *sorted(STRATEGY_REGISTRY))


@router.get(
    "/backtests/{ticker}",
    response_model=BacktestResponse,
    tags=["backtesting"],
)
def backtest_ticker(
    ticker: str,
    period: Annotated[str, Query(description="History window")] = "1y",
    interval: Annotated[str, Query(description="Bar interval")] = "1d",
    strategy: Annotated[str, Query(description="consensus or a strategy name")] = "consensus",
    initial_cash: Annotated[float, Query(gt=0)] = 100_000,
    risk_per_trade: Annotated[float, Query(gt=0, le=1)] = 0.01,
    max_position_pct: Annotated[float, Query(gt=0, le=1)] = 0.10,
    market_data: MarketDataService = Depends(get_market_data_service),
) -> dict:
    """Fetch validated history and simulate one strategy over it."""
    if strategy not in _VALID_STRATEGIES:
        raise HTTPException(
            status_code=422,
            detail=f"strategy must be one of: {', '.join(_VALID_STRATEGIES)}",
        )
    try:
        fetched = market_data.fetch_and_store(ticker, period=period, interval=interval)
        result = run_backtest(
            fetched["data"],
            strategy=strategy,
            config=BacktestConfig(
                initial_cash=initial_cash,
                risk_per_trade=risk_per_trade,
                max_position_pct=max_position_pct,
            ),
        )
        return {
            "ticker": fetched["ticker"],
            "period": period,
            "interval": interval,
            **result.to_dict(),
        }
    except Exception as exc:
        _raise_market_data_error(exc)


@router.get(
    "/backtests/{ticker}/optimize",
    response_model=OptimizationResponse,
    tags=["backtesting"],
)
def optimize_ticker(
    ticker: str,
    period: Annotated[str, Query(description="History window")] = "2y",
    interval: Annotated[str, Query(description="Bar interval")] = "1d",
    method: Annotated[str, Query(description="moving_average or rsi")] = "moving_average",
    initial_cash: Annotated[float, Query(gt=0)] = 100_000,
    top_n: Annotated[int, Query(ge=1, le=50)] = 10,
    fast_windows: Annotated[str, Query(description="Comma-separated values")] = "5,10,15,20,25,30",
    slow_windows: Annotated[str, Query(description="Comma-separated values")] = "30,40,50,60,80,100",
    rsi_periods: Annotated[str, Query(description="Comma-separated values")] = "7,14,21",
    market_data: MarketDataService = Depends(get_market_data_service),
) -> dict:
    """Grid-search strategy parameters and return the ranked combinations."""
    if method not in {"moving_average", "rsi"}:
        raise HTTPException(status_code=422, detail="method must be moving_average or rsi")
    try:
        fetched = market_data.fetch_and_store(ticker, period=period, interval=interval)
        optimization = optimize_strategy(
            fetched["data"],
            method=method,
            config=BacktestConfig(initial_cash=initial_cash),
            top_n=top_n,
            fast_windows=_parse_int_list(fast_windows),
            slow_windows=_parse_int_list(slow_windows),
            rsi_periods=_parse_int_list(rsi_periods),
        )
        return {"ticker": fetched["ticker"], **optimization}
    except Exception as exc:
        _raise_market_data_error(exc)


def _parse_int_list(raw: str) -> list[int]:
    values: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            values.append(int(part))
        except ValueError as exc:
            raise HTTPException(
                status_code=422, detail=f"Invalid integer value: {part}"
            ) from exc
    if not values:
        raise HTTPException(status_code=422, detail="At least one parameter value is required")
    return values
