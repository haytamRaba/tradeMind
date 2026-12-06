"""Multi-portfolio, correlation, risk-parity, and rebalancing endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.agents.trading_agent.graph import TradingAgent
from app.api.dependencies import get_market_data_service, get_trading_agent
from app.api.routes.market_data import _raise_market_data_error
from app.api.schemas.portfolios import (
    CorrelationResponse,
    PortfolioCreateRequest,
    PortfolioSummary,
    RebalanceRequest,
    RebalanceResponse,
    RiskParityResponse,
)
from app.market_data.service import MarketDataService, MarketDataServiceStockNotFound
from app.portfolio.allocation import (
    equal_weights,
    rebalance_plan,
    risk_parity_weights,
)
from app.portfolio.correlation import correlation_matrix
from app.strategies.base import TradeSignal

router = APIRouter()


@router.get("/portfolios", response_model=list[PortfolioSummary], tags=["portfolios"])
def list_portfolios(agent: TradingAgent = Depends(get_trading_agent)) -> list[dict]:
    return agent.list_portfolios()


@router.post(
    "/portfolios",
    response_model=PortfolioSummary,
    status_code=201,
    tags=["portfolios"],
)
def create_portfolio(
    request: PortfolioCreateRequest,
    agent: TradingAgent = Depends(get_trading_agent),
) -> dict:
    try:
        snapshot = agent.create_portfolio(request.name, request.starting_cash)
        return {
            "name": snapshot["name"],
            "starting_cash": float(snapshot["starting_cash"]),
            "cash": float(snapshot["cash"]),
            "equity": float(snapshot["equity"]),
            "market_exposure": float(snapshot["market_exposure"]),
            "positions": len(snapshot["positions"]),
        }
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get(
    "/portfolios/{name}/correlations",
    response_model=CorrelationResponse,
    tags=["portfolios"],
)
def portfolio_correlations(
    name: str,
    tickers: Annotated[str | None, Query(description="Comma-separated symbols")] = None,
    market_data: MarketDataService = Depends(get_market_data_service),
    agent: TradingAgent = Depends(get_trading_agent),
) -> dict:
    selected = _selected_tickers(tickers, agent, name)
    if len(selected) < 2:
        raise HTTPException(
            status_code=422,
            detail="At least two tickers (or one open position plus a ticker) are required",
        )
    try:
        bars = _bars_for(market_data, selected, period="6mo", interval="1d")
        return {
            "tickers": selected,
            "matrix": correlation_matrix(bars),
        }
    except Exception as exc:
        _raise_market_data_error(exc)


@router.get(
    "/portfolios/{name}/risk-parity",
    response_model=RiskParityResponse,
    tags=["portfolios"],
)
def portfolio_risk_parity(
    name: str,
    tickers: Annotated[str | None, Query(description="Comma-separated symbols")] = None,
    window: Annotated[int, Query(ge=5, le=252)] = 20,
    market_data: MarketDataService = Depends(get_market_data_service),
    agent: TradingAgent = Depends(get_trading_agent),
) -> dict:
    selected = _selected_tickers(tickers, agent, name)
    if not selected:
        raise HTTPException(status_code=422, detail="At least one ticker is required")
    try:
        bars = _bars_for(market_data, selected, period="6mo", interval="1d")
        return {
            "tickers": selected,
            "window": window,
            "weights": risk_parity_weights(bars, window=window),
        }
    except Exception as exc:
        _raise_market_data_error(exc)


@router.post(
    "/portfolios/{name}/rebalance",
    response_model=RebalanceResponse,
    tags=["portfolios"],
)
def rebalance_portfolio(
    name: str,
    request: RebalanceRequest,
    market_data: MarketDataService = Depends(get_market_data_service),
    agent: TradingAgent = Depends(get_trading_agent),
) -> dict:
    """Build (and optionally execute) a whole-share rebalance plan."""
    selected = request.tickers or _position_tickers(agent, name)
    if not selected:
        raise HTTPException(status_code=422, detail="At least one ticker is required")
    try:
        bars = _bars_for(
            market_data, selected, period=request.period, interval=request.interval
        )
        latest_prices = {
            ticker: float(ticker_bars[-1]["close"])
            for ticker, ticker_bars in bars.items()
            if ticker_bars
        }
        snapshot = agent.get_portfolio(name)
        equity = float(snapshot["equity"])
        weights = _target_weights(request, selected, bars)
        plan = rebalance_plan(
            positions=snapshot["positions"],
            target_weights=weights,
            latest_prices=latest_prices,
            equity=equity,
        )
        executed = []
        if request.execute:
            executed = _execute_plan(agent, name, plan, latest_prices)
        return {
            "portfolio": snapshot["name"],
            "method": request.method,
            "equity": equity,
            "weights": weights,
            "plan": plan,
            "executed": executed,
        }
    except Exception as exc:
        _raise_market_data_error(exc)


def _target_weights(
    request: RebalanceRequest,
    tickers: list[str],
    bars: dict[str, list[dict]],
) -> dict[str, float]:
    if request.method == "custom":
        raw = request.target_weights or {}
        if not raw:
            raise ValueError("target_weights is required when method='custom'")
        total = sum(raw.values())
        if total <= 0:
            raise ValueError("target_weights must sum to a positive value")
        return {ticker: weight / total for ticker, weight in raw.items()}
    if request.method == "risk_parity":
        return risk_parity_weights(bars)
    return equal_weights(tickers)


def _execute_plan(
    agent: TradingAgent,
    portfolio: str,
    plan: list[dict],
    latest_prices: dict[str, float],
) -> list[dict]:
    results = []
    day = datetime.now(timezone.utc).strftime("%Y%m%d")
    for item in plan:
        ticker = item["ticker"]
        price = latest_prices[ticker]
        side = item["side"]
        try:
            if side == "BUY":
                result = agent.paper_trading.execute(
                    ticker=ticker,
                    signal=TradeSignal.BUY,
                    entry_price=price,
                    stop_loss=price * 0.95,
                    take_profit=price * 1.10,
                    idempotency_key=f"rebalance-{portfolio}-{ticker}-{day}-buy"[:64],
                    portfolio=portfolio,
                )
            else:
                result = agent.paper_trading.execute(
                    ticker=ticker,
                    signal=TradeSignal.SELL,
                    entry_price=price,
                    stop_loss=None,
                    take_profit=None,
                    idempotency_key=f"rebalance-{portfolio}-{ticker}-{day}-sell"[:64],
                    portfolio=portfolio,
                    quantity=Decimal(str(item["quantity"])),
                )
            results.append(result)
        except Exception as exc:  # keep the remaining plan executable
            results.append({"ticker": ticker, "side": side, "error": str(exc)})
    return results


def _selected_tickers(
    raw: str | None, agent: TradingAgent, portfolio: str
) -> list[str]:
    if raw:
        return list(
            dict.fromkeys(
                ticker.strip().upper() for ticker in raw.split(",") if ticker.strip()
            )
        )
    return _position_tickers(agent, portfolio)


def _position_tickers(agent: TradingAgent, portfolio: str) -> list[str]:
    snapshot = agent.get_portfolio(portfolio)
    return [position["ticker"] for position in snapshot["positions"]]


def _bars_for(
    market_data: MarketDataService,
    tickers: list[str],
    *,
    period: str,
    interval: str,
) -> dict[str, list[dict]]:
    bars: dict[str, list[dict]] = {}
    for ticker in tickers:
        try:
            bars[ticker] = market_data.get_history(ticker)
        except MarketDataServiceStockNotFound:
            fetched = market_data.fetch_and_store(
                ticker, period=period, interval=interval
            )
            bars[ticker] = fetched["data"]
    return bars
