"""Persistent, single-account paper trading with deterministic risk checks."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.alerts.service import AlertService
from app.config import Settings, get_settings
from app.database.models import PaperOrder, PaperPosition, Stock
from app.database.repositories import HistoricalPriceRepository, StockRepository
from app.execution.broker_interface import BrokerFill, BrokerInterface
from app.execution.casablanca import is_casablanca, validate_execution
from app.execution.currency import CurrencyConverter
from app.execution.repositories import PaperOrderRepository, PaperPortfolioRepository
from app.portfolio.correlation import max_pairwise_correlation
from app.risk.limits import RiskLimits
from app.risk.position_sizing import PositionSizer
from app.risk.risk_validator import RiskRejected, RiskValidator
from app.strategies.base import TradeSignal

ZERO = Decimal("0")


class PaperBroker(BrokerInterface):
    """Simulate market fills with a spread, adverse slippage and commission."""

    def __init__(self, settings: Settings | None = None) -> None:
        settings = settings or get_settings()
        self.spread = Decimal(str(settings.paper_spread_bps)) / Decimal("20000")
        self.slippage = Decimal(str(settings.paper_slippage_bps)) / Decimal("10000")
        self.fee_rate = Decimal(str(settings.paper_fee_bps)) / Decimal("10000")

    def estimate_market_order(
        self, *, side: str, quantity: Decimal, reference_price: Decimal
    ) -> BrokerFill:
        if side not in {"BUY", "SELL"} or quantity <= 0 or reference_price <= 0:
            raise ValueError("Paper broker received an invalid order")
        impact = self.spread + self.slippage
        price = reference_price * (1 + impact if side == "BUY" else 1 - impact)
        return BrokerFill(quantity=quantity, price=price, fee=quantity * price * self.fee_rate)

    def execute_market_order(
        self, *, side: str, quantity: Decimal, reference_price: Decimal
    ) -> BrokerFill:
        return self.estimate_market_order(side=side, quantity=quantity, reference_price=reference_price)


class PaperTradingService:
    """Apply paper orders to the account only after deterministic risk checks."""

    def __init__(
        self,
        session: Session,
        *,
        settings: Settings | None = None,
        broker: BrokerInterface | None = None,
        fx_provider=None,
    ) -> None:
        self.session = session
        self.settings = settings or get_settings()
        self.portfolios = PaperPortfolioRepository(session)
        self.orders = PaperOrderRepository(session)
        self.stocks = StockRepository(session)
        self.prices = HistoricalPriceRepository(session)
        self.broker = broker or PaperBroker(self.settings)
        self.currencies = CurrencyConverter(fx_provider)
        self.risk = RiskValidator(RiskLimits.from_settings(self.settings), PositionSizer())
        self.alerts = AlertService(session, settings=self.settings)

    def execute(
        self,
        *,
        ticker: str,
        signal: TradeSignal,
        entry_price: float,
        stop_loss: float | None,
        take_profit: float | None,
        idempotency_key: str,
        portfolio: str = "default",
        quantity: Decimal | None = None,
        risk_limits: RiskLimits | None = None,
        price_currency: str | None = None,
        execution_timestamp: datetime | None = None,
        quote_source: str | None = None,
    ) -> dict[str, Any]:
        symbol = ticker.strip().upper()
        side = signal.value
        if side not in {TradeSignal.BUY.value, TradeSignal.SELL.value}:
            return {
                "ticker": symbol,
                "side": side,
                "status": "SKIPPED",
                "quantity": ZERO,
                "execution_price": Decimal(str(entry_price)),
                "realized_pnl": ZERO,
                "idempotency_key": idempotency_key,
                "message": "Only BUY or SELL research signals can be sent to the paper broker.",
                "replayed": False,
            }
        if not idempotency_key or len(idempotency_key) > 64:
            raise ValueError("idempotency_key must contain between 1 and 64 characters")
        price = Decimal(str(entry_price))
        stop = Decimal(str(stop_loss)) if stop_loss is not None else None
        target = Decimal(str(take_profit)) if take_profit is not None else None
        if price <= 0:
            raise ValueError("Entry price must be positive")
        requested_quantity = Decimal(quantity) if quantity is not None else None
        if requested_quantity is not None and (
            requested_quantity <= 0 or requested_quantity != requested_quantity.to_integral_value()
        ):
            raise ValueError("Order quantity must be a positive whole number")

        account = self.portfolios.get_or_create(
            portfolio, Decimal(str(self.settings.paper_initial_cash))
        )
        stock = self.stocks.get_by_symbol(symbol)
        if stock is None:
            raise ValueError(f"No stored market data exists for '{symbol}'")
        source_currency = price_currency or stock.currency
        if not source_currency:
            raise ValueError(f"Quote currency is unknown for '{symbol}'")
        rate = self.currencies.rate(source_currency, account.currency)
        price *= rate
        stop = stop * rate if stop is not None else None
        target = target * rate if target is not None else None
        prior = self.orders.get_by_key(idempotency_key)
        if prior is not None:
            if (
                prior.portfolio_id != account.id
                or prior.stock_id != stock.id
                or prior.side != side
                or prior.stop_loss != stop
                or prior.take_profit != target
            ):
                raise ValueError("idempotency_key was already used for a different order")
            return self._serialize_order(prior, symbol, account.cash, replayed=True)

        if is_casablanca(stock):
            estimate = self.broker.estimate_market_order(
                side=side, quantity=Decimal("1"), reference_price=price
            )
            quote_to_account = self.currencies.rate(stock.currency, account.currency)
            validate_execution(
                stock=stock, timestamp=execution_timestamp or datetime.now(timezone.utc),
                quote_price=estimate.price / quote_to_account, settings=self.settings, source=quote_source,
            )

        positions = self.portfolios.positions(account.id)
        position = next((item for item, linked_stock in positions if linked_stock.id == stock.id), None)
        marks = self._position_marks(positions, symbol, price, account_currency=account.currency)
        equity = account.cash + sum((item["market_value"] for item in marks), ZERO)
        total_exposure = sum((item["market_value"] for item in marks), ZERO)
        current_mark = next((item for item in marks if item["ticker"] == symbol), None)
        current_value = current_mark["market_value"] if current_mark else ZERO

        if side == TradeSignal.BUY.value:
            if position is None and positions:
                violation = self._correlation_violation(symbol, positions)
                if violation is not None:
                    reason = (
                        f"Correlation limit: {symbol} is "
                        f"{violation['correlation']:.2f} correlated with open "
                        f"position {violation['ticker']} "
                        f"(max {violation['threshold']:.2f})."
                    )
                    rejected = self._reject(
                        account.id, stock.id, side, price, stop, target, idempotency_key, reason
                    )
                    self.alerts.create(
                        severity="INFO",
                        category="order_rejected",
                        message=reason,
                        ticker=symbol,
                        payload={"rule": "correlation", **violation},
                    )
                    return self._serialize_order(rejected, symbol, account.cash)
            try:
                validator = (
                    RiskValidator(risk_limits, self.risk.sizer)
                    if risk_limits is not None
                    else self.risk
                )
                estimate = self.broker.estimate_market_order(
                    side=side, quantity=Decimal("1"), reference_price=price
                )
                quantity = validator.validate_buy(
                    equity=equity,
                    cash=account.cash,
                    entry_price=estimate.price + estimate.fee,
                    stop_loss=stop,
                    take_profit=target,
                    position_count=len(positions),
                    already_holding=position is not None,
                    position_value=current_value,
                    total_exposure=total_exposure,
                    realized_pnl_today=self.orders.realized_pnl_today(account.id),
                )
                if requested_quantity is not None:
                    quantity = min(quantity, requested_quantity)
            except RiskRejected as exc:
                rejected = self._reject(
                    account.id, stock.id, side, price, stop, target, idempotency_key, str(exc)
                )
                self.alerts.create(
                    severity="INFO",
                    category="order_rejected",
                    message=str(exc),
                    ticker=symbol,
                    payload={"side": side, "price": float(price)},
                )
                return self._serialize_order(rejected, symbol, account.cash)
        else:
            if position is None:
                rejected = self._reject(
                    account.id,
                    stock.id,
                    side,
                    price,
                    stop,
                    target,
                    idempotency_key,
                    "There is no open position to close.",
                )
                self.alerts.create(
                    severity="INFO",
                    category="order_rejected",
                    message="There is no open position to close.",
                    ticker=symbol,
                )
                return self._serialize_order(rejected, symbol, account.cash)
            requested = Decimal(quantity) if quantity is not None else Decimal(position.quantity)
            if requested <= 0:
                raise ValueError("Sell quantity must be positive")
            quantity = min(requested, Decimal(position.quantity))

        fill = self.broker.execute_market_order(
            side=side, quantity=quantity, reference_price=price
        )
        realized = ZERO
        if side == TradeSignal.BUY.value:
            old_quantity = Decimal(position.quantity) if position else ZERO
            old_cost = Decimal(position.average_entry_price) if position else ZERO
            new_quantity = old_quantity + fill.quantity
            average = ((old_quantity * old_cost) + (fill.quantity * fill.price) + fill.fee) / new_quantity
            if position:
                position.quantity = new_quantity
                position.average_entry_price = average
                position.stop_loss = max(Decimal(position.stop_loss), stop or ZERO)
                if target is not None:
                    position.take_profit = max(
                        Decimal(position.take_profit or ZERO), target
                    )
            else:
                assert stop is not None
                self.session.add(
                    PaperPosition(
                        portfolio_id=account.id,
                        stock_id=stock.id,
                        quantity=new_quantity,
                        average_entry_price=average,
                        stop_loss=stop,
                        take_profit=target,
                    )
                )
            account.cash -= fill.quantity * fill.price + fill.fee
            stored_stop = stop
            stored_target = target
        else:
            assert position is not None
            realized = (fill.price - Decimal(position.average_entry_price)) * fill.quantity - fill.fee
            account.cash += fill.quantity * fill.price - fill.fee
            remaining = Decimal(position.quantity) - fill.quantity
            if remaining <= 0:
                self.session.delete(position)
                stored_stop = None
                stored_target = None
            else:
                position.quantity = remaining
                stored_stop = Decimal(position.stop_loss)
                stored_target = (
                    Decimal(position.take_profit)
                    if position.take_profit is not None
                    else None
                )

        account.updated_at = datetime.now(timezone.utc)
        order = PaperOrder(
            portfolio_id=account.id,
            stock_id=stock.id,
            idempotency_key=idempotency_key,
            side=side,
            status="FILLED",
            quantity=fill.quantity,
            execution_price=fill.price,
            stop_loss=stored_stop,
            take_profit=stored_target,
            realized_pnl=realized,
            fee=fill.fee,
        )
        self.orders.add(order)
        return self._serialize_order(order, symbol, account.cash)

    def get_portfolio(self, portfolio: str = "default") -> dict[str, Any]:
        account = self.portfolios.get_or_create(
            portfolio, Decimal(str(self.settings.paper_initial_cash))
        )
        positions = self.portfolios.positions(account.id)
        marks = self._position_marks(positions, account_currency=account.currency)
        exposure = sum((item["market_value"] for item in marks), ZERO)
        unrealized = sum((item["unrealized_pnl"] for item in marks), ZERO)
        return {
            "name": account.name,
            "currency": account.currency,
            "starting_cash": account.starting_cash,
            "cash": account.cash,
            "equity": account.cash + exposure,
            "market_exposure": exposure,
            "unrealized_pnl": unrealized,
            "realized_pnl_today": self.orders.realized_pnl_today(account.id),
            "positions": marks,
        }

    def get_orders(self, limit: int = 100, portfolio: str = "default") -> list[dict[str, Any]]:
        account = self.portfolios.get_or_create(
            portfolio, Decimal(str(self.settings.paper_initial_cash))
        )
        rows = self.orders.list_recent(account.id, limit=limit)
        return [
            self._serialize_order(row, self._symbol_for_stock(row.stock_id), None)
            for row in rows
        ]

    def monitor_protective_levels(
        self, *, skip_tickers: set[str] | None = None, portfolio: str = "default"
    ) -> list[dict[str, Any]]:
        """Close positions when the most recent stored bar crosses a level."""
        account = self.portfolios.get_or_create(
            portfolio, Decimal(str(self.settings.paper_initial_cash))
        )
        positions = self.portfolios.positions(account.id)
        exits = []
        skipped = {ticker.upper() for ticker in (skip_tickers or set())}
        for position, stock in positions:
            if stock.symbol in skipped:
                continue
            latest = self.prices.get_latest(stock.symbol, limit=1)
            if not latest:
                continue
            if not stock.currency:
                continue
            price = self.currencies.convert(Decimal(str(latest[0].close)), stock.currency, account.currency)
            stop = Decimal(position.stop_loss)
            target = Decimal(position.take_profit) if position.take_profit is not None else None
            reason = "Protective stop crossed by the latest stored bar." if price <= stop else None
            if reason is None and target is not None and price >= target:
                reason = "Take-profit crossed by the latest stored bar."
            if reason is None:
                continue
            timestamp = latest[0].timestamp.isoformat().replace(":", "").replace("+", "")
            result = self.execute(
                ticker=stock.symbol,
                signal=TradeSignal.SELL,
                entry_price=float(price),
                stop_loss=None,
                take_profit=None,
                idempotency_key=f"protect-{position.id}-{timestamp}"[:64],
                portfolio=portfolio,
                price_currency=account.currency,
            )
            result["message"] = reason
            severity = "WARNING" if "stop" in reason.lower() else "INFO"
            self.alerts.create(
                severity=severity,
                category="protective_exit",
                message=reason,
                ticker=stock.symbol,
                payload=result,
            )
            exits.append(result)
        return exits

    def list_portfolios(self) -> list[dict[str, Any]]:
        """Return lightweight summaries for every named paper portfolio."""
        summaries = []
        for account in self.portfolios.list_all():
            snapshot = self.get_portfolio(account.name)
            summaries.append(
                {
                    "name": account.name,
                    "starting_cash": snapshot["starting_cash"],
                    "cash": snapshot["cash"],
                    "equity": snapshot["equity"],
                    "market_exposure": snapshot["market_exposure"],
                    "positions": len(snapshot["positions"]),
                }
            )
        return summaries

    def create_portfolio(
        self, name: str, starting_cash: float | None = None, *, currency: str = "USD"
    ) -> dict[str, Any]:
        """Create a named paper portfolio with its own cash and positions."""
        cash = Decimal(str(starting_cash or self.settings.paper_initial_cash))
        account = self.portfolios.create(name, cash, currency=currency)
        return self.get_portfolio(account.name)

    def _correlation_violation(
        self, symbol: str, positions: list[tuple[PaperPosition, Any]]
    ) -> dict[str, Any] | None:
        """Reject a new BUY when it is too correlated with an open position."""
        existing = [stock.symbol for _, stock in positions]
        if not existing:
            return None
        bars_by_ticker = {
            ticker: self._correlation_bars(ticker) for ticker in [*existing, symbol]
        }
        return max_pairwise_correlation(
            symbol,
            existing,
            bars_by_ticker,
            threshold=self.risk.limits.max_correlation,
        )

    def _correlation_bars(self, ticker: str) -> list[dict[str, Any]]:
        return [
            {"timestamp": row.timestamp.isoformat(), "close": row.close}
            for row in self.prices.get_for_symbol(ticker)
        ]

    def _position_marks(
        self,
        positions: list[tuple[PaperPosition, Any]],
        focus_ticker: str | None = None,
        focus_price: Decimal | None = None,
        *,
        account_currency: str = "USD",
    ) -> list[dict[str, Any]]:
        marks = []
        for position, stock in positions:
            latest = self.prices.get_latest(stock.symbol, limit=1)
            if latest and not stock.currency:
                raise ValueError(f"Quote currency is unknown for '{stock.symbol}'")
            market_price = (
                focus_price
                if focus_ticker == stock.symbol and focus_price is not None
                else self.currencies.convert(Decimal(str(latest[0].close)), stock.currency, account_currency)
                if latest and stock.currency
                else Decimal(position.average_entry_price)
            )
            quantity = Decimal(position.quantity)
            average = Decimal(position.average_entry_price)
            marks.append(
                {
                    "ticker": stock.symbol,
                    "quantity": quantity,
                    "average_entry_price": average,
                    "stop_loss": Decimal(position.stop_loss),
                    "take_profit": Decimal(position.take_profit) if position.take_profit is not None else None,
                    "latest_price": market_price,
                    "market_value": quantity * market_price,
                    "unrealized_pnl": quantity * (market_price - average),
                }
            )
        return marks

    def _reject(
        self,
        portfolio_id: int,
        stock_id: int,
        side: str,
        price: Decimal,
        stop: Decimal | None,
        target: Decimal | None,
        key: str,
        reason: str,
    ) -> PaperOrder:
        order = PaperOrder(
            portfolio_id=portfolio_id,
            stock_id=stock_id,
            idempotency_key=key,
            side=side,
            status="REJECTED",
            quantity=ZERO,
            execution_price=price,
            stop_loss=stop,
            take_profit=target,
            realized_pnl=ZERO,
            rejection_reason=reason,
        )
        return self.orders.add(order)

    def _symbol_for_stock(self, stock_id: int) -> str:
        stock = self.session.get(Stock, stock_id)
        if stock is None:
            return "UNKNOWN"
        return stock.symbol

    @staticmethod
    def _serialize_order(
        order: PaperOrder, ticker: str, cash: Decimal | None, replayed: bool = False
    ) -> dict[str, Any]:
        return {
            "order_id": order.id,
            "ticker": ticker,
            "side": order.side,
            "status": order.status,
            "quantity": order.quantity,
            "execution_price": order.execution_price,
            "stop_loss": order.stop_loss,
            "take_profit": order.take_profit,
            "realized_pnl": order.realized_pnl,
            "fee": order.fee,
            "cash_after": cash,
            "idempotency_key": order.idempotency_key,
            "message": order.rejection_reason or "Paper order filled with simulated execution costs.",
            "replayed": replayed,
        }
