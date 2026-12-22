"""Per-browser MAD demo accounts and human-gated paper trading."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException

from app.agents.debate.agent import DebateAgent
from app.agents.rationale.agent import RationaleAgent
from app.agents.research_agent.graph import ResearchAgent
from app.agents.shared.structured import StructuredNarrator
from app.agents.trading_agent.graph import TradingAgent
from app.api.dependencies import (
    get_debate_agent,
    get_rationale_agent,
    get_research_agent,
    get_structured_narrator,
    get_trading_agent,
)
from app.api.routes.market_data import _raise_market_data_error
from app.api.schemas.demo import (
    DemoAccountResponse,
    DemoAgentRequest,
    DemoInitializeRequest,
    DemoMonitorRequest,
    DemoMonitorResponse,
    DemoProcessResponse,
)
from app.api.schemas.insights import PreTradeRequest
from app.config import get_settings
from app.demo_trading import demo_risk_limits, mad, usd_mad_rate
from app.execution.repositories import PaperPortfolioRepository
from app.agents.pre_trade import review_pre_trade
from app.strategies.base import TradeSignal

router = APIRouter()
_ACCOUNT_ID = re.compile(r"^[a-f0-9]{16,32}$")
_settings = get_settings()


def _portfolio_name(account_id: str) -> str:
    normalized = account_id.lower()
    if not _ACCOUNT_ID.fullmatch(normalized):
        raise HTTPException(status_code=422, detail="Account id must be a random 16–32 character hexadecimal token")
    return f"demo-{normalized}"


def _account_snapshot(
    account_id: str,
    agent: TradingAgent,
    *,
    initial_balance_mad: float = 10_000,
) -> dict:
    portfolio = _portfolio_name(account_id)
    snapshot = agent.get_portfolio(portfolio)
    if not snapshot["positions"]:
        return {
            "account_id": account_id.lower(),
            "portfolio": portfolio,
            "starting_balance": float(snapshot["starting_cash"]),
            "cash": float(snapshot["cash"]),
            "equity": float(snapshot["equity"]),
            "market_exposure": 0,
            "realized_pnl_today": float(snapshot["realized_pnl_today"]),
            "positions": [],
            "usd_mad_rate": None,
        }

    for position in snapshot["positions"]:
        try:
            agent.market_data.fetch_latest_and_store(position["ticker"])
        except Exception:
            pass
    snapshot = agent.get_portfolio(portfolio)
    rate = usd_mad_rate(agent.market_data.provider)
    positions = []
    exposure = Decimal("0")
    unrealized = Decimal("0")
    for raw in snapshot["positions"]:
        latest = Decimal(str(raw["latest_price"]))
        quantity = Decimal(str(raw["quantity"]))
        average = Decimal(str(raw["average_entry_price"]))
        market_value = quantity * latest
        pnl = quantity * (latest - average)
        exposure += market_value
        unrealized += pnl
        positions.append(
            {
                **raw,
                "average_entry_price": float(average),
                "latest_price": float(latest),
                "market_value": float(market_value),
                "unrealized_pnl": float(pnl),
                "stop_loss": float(raw["stop_loss"]),
                "take_profit": float(raw["take_profit"]) if raw["take_profit"] is not None else None,
            }
        )
    cash = Decimal(str(snapshot["cash"]))
    return {
        "account_id": account_id.lower(),
        "portfolio": portfolio,
        "starting_balance": float(snapshot["starting_cash"]),
        "cash": float(cash),
        "equity": float(cash + exposure),
        "market_exposure": float(exposure),
        "unrealized_pnl": float(unrealized),
        "realized_pnl_today": float(snapshot["realized_pnl_today"]),
        "positions": positions,
        "usd_mad_rate": float(rate),
    }


@router.post(
    "/demo/accounts/{account_id}/initialize",
    response_model=DemoAccountResponse,
    tags=["demo trading"],
)
def initialize_demo_account(
    account_id: str,
    request: DemoInitializeRequest,
    agent: TradingAgent = Depends(get_trading_agent),
) -> dict:
    """Create a browser-scoped paper account, defaulting to 10,000 MAD."""
    portfolio = _portfolio_name(account_id)
    existing = next((p for p in agent.list_portfolios() if p["name"] == portfolio), None)
    if existing is None:
        try:
            agent.create_portfolio(portfolio, request.policy.starting_balance_mad, currency="MAD")
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _account_snapshot(
        account_id,
        agent,
        initial_balance_mad=request.policy.starting_balance_mad,
    )


@router.get(
    "/demo/accounts/{account_id}",
    response_model=DemoAccountResponse,
    tags=["demo trading"],
)
def get_demo_account(
    account_id: str,
    agent: TradingAgent = Depends(get_trading_agent),
) -> dict:
    portfolio = _portfolio_name(account_id)
    if not any(p["name"] == portfolio for p in agent.list_portfolios()):
        raise HTTPException(status_code=404, detail="Demo account has not been initialized")
    return _account_snapshot(account_id, agent)


@router.post(
    "/demo/accounts/{account_id}/process",
    response_model=DemoProcessResponse,
    tags=["demo trading"],
)
def process_demo_request(
    account_id: str,
    request: DemoAgentRequest,
    research_agent: ResearchAgent = Depends(get_research_agent),
    rationale_agent: RationaleAgent = Depends(get_rationale_agent),
    debate_agent: DebateAgent = Depends(get_debate_agent),
    trading_agent: TradingAgent = Depends(get_trading_agent),
    narrator: StructuredNarrator = Depends(get_structured_narrator),
) -> dict:
    """Analyze a user request, teach first, and paper-execute only when allowed."""
    portfolio = _portfolio_name(account_id)
    if not any(p["name"] == portfolio for p in trading_agent.list_portfolios()):
        raise HTTPException(status_code=404, detail="Initialize the demo account first")
    if request.mode == "automatic" and not request.active:
        raise HTTPException(status_code=409, detail="Activate the demo agent before using automatic mode")
    if request.mode == "teacher" and request.active:
        # Teacher mode remains confirmation-gated even if automatic mode was enabled earlier.
        request.active = False
    if request.agent_role == "research" and (request.validated or request.mode == "automatic"):
        raise HTTPException(status_code=409, detail="The research agent cannot submit paper orders")
    if request.agent_role == "trading" and request.validated and (
        not request.expected_signal or not request.reference_price_usd
    ):
        raise HTTPException(status_code=409, detail="Review the signal and reference price before validating")

    try:
        profile_options = (
            {"strategy_profile": request.strategy_profile}
            if request.strategy_profile != "consensus" else {}
        )
        report = research_agent.run(
            request.ticker,
            period=request.policy.research_period,
            interval="1d",
            **profile_options,
        )
    except Exception as exc:
        _raise_market_data_error(exc)

    rationale = rationale_agent.from_report(report)
    debate = debate_agent.from_report(report)
    result = {
        "report": report.model_dump(mode="json"),
        "rationale": rationale.model_dump(mode="json"),
        "debate": debate.model_dump(mode="json"),
        "news_sentiment": None,
        "fundamentals": None,
    }
    risk_profile = (
        "conservative"
        if request.policy.risk_per_trade_pct <= 0.01
        else "balanced"
        if request.policy.risk_per_trade_pct <= 0.02
        else "aggressive"
    )
    review = review_pre_trade(
        request.ticker,
        result,
        PreTradeRequest(
            horizon="short" if request.policy.research_period == "1mo" else "long" if request.policy.research_period == "1y" else "medium",
            risk_profile=risk_profile,
            objective="capital_preservation" if risk_profile == "conservative" else "growth",
            focus="all",
            question=request.request,
        ),
        narrator,
    )
    provider = trading_agent.market_data.provider
    try:
        rate = usd_mad_rate(provider)
        stock = trading_agent.paper_trading.stocks.get_by_symbol(report.ticker)
        if stock is None or not stock.currency:
            raise ValueError("The instrument quote currency is unavailable")
        quote_currency = stock.currency.upper()
        quote_rate = (
            rate if quote_currency == "USD" else
            Decimal("1") if quote_currency == "MAD" else
            trading_agent.paper_trading.currencies.rate(quote_currency, "MAD")
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not convert the instrument quote to MAD: {exc}") from exc

    execution = None
    if request.mode == "automatic" or request.validated:
        if request.expected_signal and report.signal.value != request.expected_signal:
            raise HTTPException(status_code=409, detail="The signal changed. Review a fresh analysis before validating.")
        current_usd = mad(report.latest_price, quote_rate) / rate
        if request.reference_price_usd and abs(current_usd - Decimal(str(request.reference_price_usd))) / Decimal(str(request.reference_price_usd)) > Decimal("0.01"):
            raise HTTPException(status_code=409, detail="The price moved more than 1%. Review a fresh analysis before validating.")
        if request.mode == "teacher" and not request.validated:
            raise HTTPException(status_code=409, detail="Validate the teacher-mode plan before execution")
        if request.mode == "automatic" and not request.active:
            raise HTTPException(status_code=409, detail="Automatic demo mode is not active")
        paper = trading_agent.paper_trading
        account = paper.portfolios.get_or_create(portfolio, Decimal(str(request.policy.starting_balance_mad)), currency="MAD")
        now = datetime.now(timezone.utc)
        recent = paper.orders.list_recent(account.id, limit=500)
        todays = [order for order in recent if order.created_at.date() == now.date() and order.status == "FILLED"]
        if request.ticker and report.signal == TradeSignal.BUY:
            if len(todays) >= request.policy.max_trades_per_day:
                raise HTTPException(status_code=429, detail="Demo account reached its daily trade limit")
            last_trade = next((order for order in recent if order.status == "FILLED"), None)
            if last_trade and request.policy.cooldown_minutes:
                elapsed = (now - last_trade.created_at).total_seconds() / 60
                if elapsed < request.policy.cooldown_minutes:
                    raise HTTPException(status_code=429, detail="Demo account is in its trade cooldown")

        limits = demo_risk_limits(request.policy, paper.settings)
        converted_report = report.model_copy(
            update={
                "latest_price": float(mad(report.latest_price, quote_rate)),
                "proposed_stop_loss": float(mad(report.proposed_stop_loss, quote_rate)) if report.proposed_stop_loss else None,
                "proposed_take_profit": float(mad(report.proposed_take_profit, quote_rate)) if report.proposed_take_profit else None,
            }
        )
        key = hashlib.sha256(f"{account_id.lower()}:{request.request_id}".encode()).hexdigest()
        try:
            execution = trading_agent.execute(
                converted_report,
                idempotency_key=key,
                portfolio=portfolio,
                risk_limits=limits,
                price_currency="MAD",
            )
        except Exception as exc:
            _raise_market_data_error(exc)

    return {
        "account_id": account_id.lower(),
        "ticker": report.ticker,
        "mode": request.mode,
        "signal": report.signal.value,
        "price_usd": float(mad(report.latest_price, quote_rate) / rate),
        "price_mad": float(mad(report.latest_price, quote_rate)),
        "usd_mad_rate": float(rate),
        "quote_currency": quote_currency,
        "quote_to_mad_rate": float(quote_rate),
        "rationale": rationale.thesis,
        "analysis": report.model_dump(mode="json"),
        "review": review.model_dump(mode="json"),
        "execution": execution,
    }


@router.post(
    "/demo/accounts/{account_id}/monitor",
    response_model=DemoMonitorResponse,
    tags=["demo trading"],
)
def monitor_demo_account(
    account_id: str,
    request: DemoMonitorRequest,
    agent: TradingAgent = Depends(get_trading_agent),
) -> dict:
    """Check demo stops, targets, and maximum holding time; exit only when authorized."""
    portfolio = _portfolio_name(account_id)
    if request.mode == "automatic" and not request.active:
        raise HTTPException(status_code=409, detail="Activate the demo agent before automatic monitoring")
    if request.mode == "teacher" and not request.validated:
        raise HTTPException(status_code=409, detail="Validate the proposed protective exits first")
    if not any(item["name"] == portfolio for item in agent.list_portfolios()):
        raise HTTPException(status_code=404, detail="Demo account has not been initialized")

    paper = agent.paper_trading
    account = paper.portfolios.get_or_create(portfolio, Decimal(str(request.policy.starting_balance_mad)), currency="MAD")
    positions = paper.portfolios.positions(account.id)
    recent_orders = paper.orders.list_recent(account.id, limit=500)
    now = datetime.now(timezone.utc)
    checked: list[str] = []
    errors: list[dict[str, str]] = []
    exits: list[dict] = []
    try:
        rate = usd_mad_rate(agent.market_data.provider)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not retrieve USD/MAD conversion quote: {exc}") from exc

    for position, stock in positions:
        try:
            latest = agent.market_data.fetch_latest_and_store(stock.symbol)["data"][-1]
            if not stock.currency:
                raise ValueError("The instrument quote currency is unavailable")
            quote_rate = rate if stock.currency.upper() == "USD" else paper.currencies.rate(stock.currency, "MAD")
            price_mad = mad(latest["close"], quote_rate)
            checked.append(stock.symbol)
            stop = Decimal(position.stop_loss)
            target = Decimal(position.take_profit) if position.take_profit is not None else None
            reason = None
            if price_mad <= stop:
                reason = "stop_loss"
            elif target is not None and price_mad >= target:
                reason = "take_profit"

            ticker_orders = [
                order
                for order in recent_orders
                if order.stock_id == stock.id and order.status == "FILLED"
            ]
            latest_sell = next(
                (order.created_at for order in ticker_orders if order.side == "SELL"),
                None,
            )
            buy_dates = [
                order.created_at
                for order in ticker_orders
                if order.side == "BUY" and (latest_sell is None or order.created_at > latest_sell)
            ]
            opened_at = min(buy_dates) if buy_dates else now
            held_days = max(0, (now - opened_at).days)
            if reason is None and held_days >= request.policy.max_holding_days:
                reason = "max_holding_time"
            if reason is None:
                continue

            key = hashlib.sha256(
                f"{account_id.lower()}:{stock.symbol}:{opened_at.isoformat()}:{reason}".encode()
            ).hexdigest()
            result = paper.execute(
                ticker=stock.symbol,
                signal=TradeSignal.SELL,
                entry_price=float(price_mad),
                stop_loss=None,
                take_profit=None,
                idempotency_key=key,
                portfolio=portfolio,
                quantity=Decimal(position.quantity),
                price_currency="MAD",
            )
            exits.append({"ticker": stock.symbol, "reason": reason, "held_days": held_days, "order": result})
        except Exception as exc:
            errors.append({"ticker": stock.symbol, "message": str(exc)})

    return {"account_id": account_id.lower(), "checked": checked, "errors": errors, "exits": exits}
