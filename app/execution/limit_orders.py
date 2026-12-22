"""Persist and match paper limit instructions against subsequent stored bars."""

from decimal import Decimal, ROUND_FLOOR
from datetime import datetime, timedelta, timezone
from hashlib import sha256

from sqlalchemy import func, select

from app.database.models import PaperLimitExecution, PaperLimitOrder, PaperPortfolio, Stock
from app.execution.casablanca import is_casablanca, validate_execution
from app.execution.paper_trading import PaperTradingService
from app.strategies.base import TradeSignal


class LimitOrderService:
    def __init__(self, paper: PaperTradingService, *, participation: Decimal = Decimal("0.01")):
        if not 0 < participation <= 1:
            raise ValueError("Participation must be greater than zero and at most one")
        self.paper = paper
        self.session = paper.session
        self.participation = participation

    def _account(self, name: str) -> PaperPortfolio:
        account = self.session.scalar(
            select(PaperPortfolio).where(PaperPortfolio.name == name.strip().lower()).with_for_update()
        )
        if account is None:
            raise ValueError("Portfolio does not exist")
        return account

    def submit(self, *, portfolio: str, ticker: str, side: str, quantity: Decimal,
               limit_price: Decimal, client_key: str, stop_loss: Decimal | None = None,
               take_profit: Decimal | None = None) -> dict:
        account = self._account(portfolio)
        stock = self.paper.stocks.get_by_symbol(ticker.strip().upper())
        if stock is None:
            raise ValueError("Instrument does not exist")
        if side not in {"BUY", "SELL"} or not client_key or len(client_key) > 64:
            raise ValueError("Invalid side or client key")
        if not quantity.is_finite() or quantity <= 0 or quantity != quantity.to_integral_value():
            raise ValueError("Quantity must be a positive whole number")
        if not limit_price.is_finite() or limit_price <= 0:
            raise ValueError("Limit price must be positive")
        if side == "BUY" and (
            stop_loss is None or not stop_loss.is_finite() or not 0 < stop_loss < limit_price
            or (take_profit is not None and (not take_profit.is_finite() or take_profit <= limit_price))
        ):
            raise ValueError("BUY requires a stop below the limit and a target above it")
        if side == "SELL" and (stop_loss is not None or take_profit is not None):
            raise ValueError("SELL does not accept protective levels")
        prior = self.session.scalar(select(PaperLimitOrder).where(
            PaperLimitOrder.portfolio_id == account.id, PaperLimitOrder.client_key == client_key
        ))
        if prior:
            if (prior.stock_id, prior.side, prior.quantity, prior.limit_price, prior.stop_loss, prior.take_profit) != (
                stock.id, side, quantity, limit_price, stop_loss, take_profit
            ):
                raise ValueError("Client key was already used for a different limit order")
            return self.serialize(prior)
        order = PaperLimitOrder(
            portfolio_id=account.id, stock_id=stock.id, side=side, quantity=quantity,
            limit_price=limit_price, stop_loss=stop_loss, take_profit=take_profit, client_key=client_key,
        )
        self.session.add(order)
        self.session.flush()
        return self.serialize(order)

    def _order(self, portfolio: str, order_id: int) -> PaperLimitOrder:
        account = self._account(portfolio)
        order = self.session.scalar(select(PaperLimitOrder).where(
            PaperLimitOrder.id == order_id, PaperLimitOrder.portfolio_id == account.id
        ).with_for_update())
        if order is None:
            raise ValueError("Limit order does not exist in this portfolio")
        return order

    def cancel(self, portfolio: str, order_id: int) -> dict:
        order = self._order(portfolio, order_id)
        if order.status in {"OPEN", "PARTIAL"}:
            order.status = "CANCELLED"
            order.reason = "Cancelled by user"
            self.session.flush()
        return self.serialize(order)

    def list_orders(self, portfolio: str) -> list[dict]:
        account = self._account(portfolio)
        orders = self.session.scalars(select(PaperLimitOrder).where(
            PaperLimitOrder.portfolio_id == account.id
        ).order_by(PaperLimitOrder.id.desc()))
        return [self.serialize(order) for order in orders]

    def symbol_for_order(self, portfolio: str, order_id: int) -> str:
        symbol = self.session.scalar(
            select(Stock.symbol).join(PaperLimitOrder, PaperLimitOrder.stock_id == Stock.id)
            .join(PaperPortfolio, PaperPortfolio.id == PaperLimitOrder.portfolio_id)
            .where(PaperLimitOrder.id == order_id, PaperPortfolio.name == portfolio.strip().lower())
        )
        if symbol is None:
            raise ValueError("Limit order does not exist in this portfolio")
        return symbol

    def match(self, portfolio: str, order_id: int) -> dict:
        order = self._order(portfolio, order_id)
        if order.status not in {"OPEN", "PARTIAL"}:
            return self.serialize(order)
        # Serialize consumption of a stock's bar across portfolios.
        stock = self.session.scalar(select(Stock).where(Stock.id == order.stock_id).with_for_update())
        bars = self.paper.prices.get_latest(stock.symbol, limit=1)
        now = datetime.now(timezone.utc)
        oldest = now - timedelta(hours=self.paper.settings.paper_limit_max_bar_age_hours)
        if not bars or not order.created_at < bars[0].timestamp <= now or bars[0].timestamp < oldest:
            return self.serialize(order)
        bar = bars[0]
        if not stock.currency:
            raise ValueError("Instrument quote currency is unavailable")
        already = self.session.scalar(select(PaperLimitExecution.id).where(
            PaperLimitExecution.limit_order_id == order.id,
            PaperLimitExecution.bar_timestamp == bar.timestamp,
        ))
        if already is not None:
            return self.serialize(order)
        account = self.session.get(PaperPortfolio, order.portfolio_id)
        reference = self.paper.currencies.convert(Decimal(str(bar.close)), stock.currency, account.currency)
        estimate = self.paper.broker.estimate_market_order(
            side=order.side, quantity=Decimal("1"), reference_price=reference
        )
        if (order.side == "BUY" and estimate.price > order.limit_price) or (
            order.side == "SELL" and estimate.price < order.limit_price
        ):
            return self.serialize(order)
        if is_casablanca(stock):
            try:
                quote_to_account = self.paper.currencies.rate(stock.currency, account.currency)
                validate_execution(
                    stock=stock, timestamp=bar.timestamp, quote_price=estimate.price / quote_to_account,
                    settings=self.paper.settings, source=bar.source,
                )
            except ValueError as exc:
                order.reason = str(exc)
                return self.serialize(order)
        used = self.session.scalar(
            select(func.coalesce(func.sum(PaperLimitExecution.quantity), 0))
            .join(PaperLimitOrder, PaperLimitOrder.id == PaperLimitExecution.limit_order_id)
            .where(PaperLimitOrder.stock_id == stock.id, PaperLimitExecution.bar_timestamp == bar.timestamp)
        )
        capacity = (Decimal(str(bar.volume or 0)) * self.participation).to_integral_value(rounding=ROUND_FLOOR)
        quantity = min(order.quantity - order.filled_quantity, capacity - Decimal(str(used or 0)))
        if quantity <= 0:
            return self.serialize(order)
        key = sha256(f"limit:{order.id}:{bar.timestamp.isoformat()}".encode()).hexdigest()
        result = self.paper.execute(
            ticker=stock.symbol, signal=TradeSignal(order.side), entry_price=reference,
            stop_loss=order.stop_loss, take_profit=order.take_profit, quantity=quantity,
            idempotency_key=key, portfolio=account.name, price_currency=account.currency,
            execution_timestamp=bar.timestamp, quote_source=bar.source,
        )
        if result["status"] != "FILLED":
            order.status = "REJECTED"
            order.reason = result["message"]
        else:
            order.reason = None
            filled = Decimal(result["quantity"])
            self.session.add(PaperLimitExecution(
                limit_order_id=order.id, paper_order_id=result["order_id"],
                bar_timestamp=bar.timestamp, quantity=filled,
            ))
            order.filled_quantity += filled
            order.status = "FILLED" if order.filled_quantity == order.quantity else "PARTIAL"
        self.session.flush()
        return self.serialize(order)

    @staticmethod
    def serialize(order: PaperLimitOrder) -> dict:
        return {
            "id": order.id, "stock_id": order.stock_id, "side": order.side,
            "status": order.status, "quantity": order.quantity, "filled_quantity": order.filled_quantity,
            "remaining_quantity": order.quantity - order.filled_quantity,
            "limit_price": order.limit_price, "stop_loss": order.stop_loss,
            "take_profit": order.take_profit, "created_at": order.created_at, "reason": order.reason,
        }
