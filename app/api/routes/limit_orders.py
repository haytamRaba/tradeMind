"""Paper limit-order instructions priced in the portfolio's currency."""

from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.agents.trading_agent.graph import TradingAgent
from app.api.dependencies import get_trading_agent
from app.execution.limit_orders import LimitOrderService

router = APIRouter(prefix="/paper-trading/limit-orders", tags=["paper trading"])


class LimitOrderRequest(BaseModel):
    portfolio: str = Field(min_length=1, max_length=48)
    ticker: str = Field(min_length=1, max_length=12)
    side: Literal["BUY", "SELL"]
    quantity: Decimal = Field(gt=0, max_digits=20, decimal_places=8)
    limit_price: Decimal = Field(gt=0, max_digits=20, decimal_places=8)
    stop_loss: Decimal | None = Field(default=None, gt=0, max_digits=20, decimal_places=8)
    take_profit: Decimal | None = Field(default=None, gt=0, max_digits=20, decimal_places=8)
    client_key: str = Field(min_length=1, max_length=64)


@router.post("", status_code=201)
def submit_limit_order(request: LimitOrderRequest, agent: TradingAgent = Depends(get_trading_agent)):
    try:
        return LimitOrderService(agent.paper_trading).submit(**request.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("")
def list_limit_orders(portfolio: str, agent: TradingAgent = Depends(get_trading_agent)):
    try:
        return LimitOrderService(agent.paper_trading).list_orders(portfolio)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{order_id}/cancel")
def cancel_limit_order(order_id: int, portfolio: str, agent: TradingAgent = Depends(get_trading_agent)):
    try:
        return LimitOrderService(agent.paper_trading).cancel(portfolio, order_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{order_id}/match")
def match_limit_order(order_id: int, portfolio: str, agent: TradingAgent = Depends(get_trading_agent)):
    """Refresh the quote and attempt a match against a subsequent bar."""
    service = LimitOrderService(agent.paper_trading)
    try:
        symbol = service.symbol_for_order(portfolio, order_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    try:
        agent.market_data.fetch_latest_and_store(symbol)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Could not refresh the market quote") from exc
    try:
        return service.match(portfolio, order_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
