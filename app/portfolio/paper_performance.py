"""Performance measures derived from the persistent paper order ledger."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select

from app.database.models import PaperOrder, PaperPortfolio
from app.execution.paper_trading import PaperTradingService


def paper_performance(paper: PaperTradingService, portfolio: str) -> dict:
    account = paper.session.scalar(
        select(PaperPortfolio).where(PaperPortfolio.name == portfolio.strip().lower())
    )
    if account is None:
        raise ValueError("Portfolio does not exist")
    orders = list(paper.session.scalars(
        select(PaperOrder).where(PaperOrder.portfolio_id == account.id)
        .order_by(PaperOrder.created_at, PaperOrder.id)
    ))
    zero = Decimal("0")
    fills = [order for order in orders if order.status == "FILLED"]
    sales = [order for order in fills if order.side == "SELL"]
    wins = sum(order.realized_pnl > 0 for order in sales)
    losses = sum(order.realized_pnl < 0 for order in sales)
    gross_profit = sum((order.realized_pnl for order in sales if order.realized_pnl > 0), zero)
    gross_loss = -sum((order.realized_pnl for order in sales if order.realized_pnl < 0), zero)
    realized = zero
    peak = Decimal(account.starting_cash)
    max_drawdown = zero
    curve = []
    for order in sales:
        realized += Decimal(order.realized_pnl)
        equity = Decimal(account.starting_cash) + realized
        peak = max(peak, equity)
        if peak > 0:
            max_drawdown = max(max_drawdown, (peak - equity) / peak)
        curve.append({"timestamp": order.created_at, "equity": equity})
    snapshot = paper.get_portfolio(account.name)
    warnings = []
    cutoff = datetime.now(timezone.utc) - timedelta(hours=paper.settings.paper_limit_max_bar_age_hours)
    for position in snapshot["positions"]:
        bars = paper.prices.get_latest(position["ticker"], limit=1)
        if not bars or bars[0].timestamp < cutoff:
            warnings.append(f"{position['ticker']} has no recent valuation bar")
    return {
        "portfolio": account.name, "currency": account.currency,
        "starting_cash": account.starting_cash, "equity": snapshot["equity"],
        "total_return_pct": (snapshot["equity"] / account.starting_cash - 1) * 100,
        "unrealized_pnl": snapshot["unrealized_pnl"], "realized_pnl": realized,
        "fees": sum((Decimal(order.fee) for order in fills), zero),
        "filled_orders": len(fills), "rejected_orders": sum(order.status == "REJECTED" for order in orders),
        "closed_sales": len(sales), "winning_sales": wins, "losing_sales": losses,
        "win_rate_pct": Decimal(wins) / len(sales) * 100 if sales else None,
        "profit_factor": gross_profit / gross_loss if gross_loss else None,
        "realized_max_drawdown_pct": max_drawdown * 100, "realized_curve": curve,
        "valuation_warnings": warnings,
    }
