"""Database models for stocks and historical market prices.

Each stock has one normalized ticker symbol. Historical prices are unique by
stock and timestamp, so fetching the same bar again updates its existing row.
All stored timestamps use UTC.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, MetaData, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column as mc
from sqlalchemy.types import BigInteger, Boolean, DateTime, Float, Integer, Numeric, String, Text, TypeDecorator

# SQLAlchemy uses this naming convention when it creates constraints.


class DateTimeUTC(TypeDecorator):  # noqa: D401
    """Timezone-aware ``DateTime`` that accepts strings as a convenience.

    ``psycopg2`` (the production driver) accepts ISO-8601 strings, but SQLite's
    heritage of the test harness requires native ``datetime`` objects.  This
    decorator normalises whatever is handed to it into a UTC-aware ``datetime``
    before it ever reaches the dialect, so the rest of the model does not have
    to think about the difference.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Any) -> datetime | None:  # type: ignore[override]
        if value is None:
            return None
        if isinstance(value, str):
            value = datetime.fromisoformat(value)
        if not isinstance(value, datetime):
            raise TypeError("timestamp values must be datetime objects or ISO strings")
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:  # type: ignore[override]
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

# ``Alembic`` + ``SQLAlchemy`` both rely on a consistent naming scheme for
# constraints so that generated migrations are stable across renames.  The
# convention is the one recommended in the SQLAlchemy docs.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}
metadata = MetaData(naming_convention=NAMING_CONVENTION)


class Base(DeclarativeBase):
    """Base class for all ORM models."""

    metadata = metadata


class Stock(Base):
    """A recognized ticker and its metadata."""

    __tablename__ = "stocks"

    id: Mapped[int] = mc(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mc(String(12), unique=True, index=True, nullable=False)
    name: Mapped[str | None] = mc(String(128), nullable=False)
    exchange: Mapped[str | None] = mc(String(16), nullable=False)
    sector: Mapped[str | None] = mc(String(64), nullable=False)
    market_cap: Mapped[float | None] = mc(Float, nullable=True)
    currency: Mapped[str | None] = mc(String(3), nullable=False)
    country: Mapped[str | None] = mc(String(32), nullable=False)
    update_at: Mapped[datetime] = mc(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # --- repository handles -----------------------------------------
    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return f"<Stock(symbol={self.symbol!r}, name={self.name!r})>"


class HistoricalPrice(Base):
    """A single OHLCV bar for a ticker, normalized to UTC.

    Imports: app/database/repositories.py (HistoricalPriceRepository), tests/test_market_data.py
    Exports: HistoricalPrice ORM model
    Data schema: OHLCV bars with stock_id, timestamp, open, high, low, close, volume, source
    User instruction: complete all phases in plan.md (add indexes for common query patterns)
    """

    __tablename__ = "historical_prices"

    id: Mapped[int] = mc(Integer, primary_key=True, autoincrement=True)
    stock_id: Mapped[int] = mc(ForeignKey("stocks.id", ondelete="CASCADE"), index=True, nullable=False)
    timestamp: Mapped[datetime] = mc(
        DateTimeUTC(), index=True, nullable=False
    )
    open: Mapped[float] = mc(Float, nullable=False)
    high: Mapped[float] = mc(Float, nullable=False)
    low: Mapped[float] = mc(Float, nullable=False)
    close: Mapped[float] = mc(Float, nullable=False)
    volume: Mapped[int] = mc(BigInteger, nullable=False)
    source: Mapped[str] = mc(String(16), nullable=False)
    created_at: Mapped[datetime] = mc(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        # One row per (stock, timestamp) -- the idempotent-insert guarantee.
        UniqueConstraint(
            "stock_id",
            "timestamp",
            name="uq_stock_timestamp",
        ),
        CheckConstraint("open > 0 AND high > 0 AND low > 0 AND close > 0", name="positive_prices"),
        CheckConstraint(
            "low <= open AND low <= close AND open <= high AND close <= high",
            name="valid_ohlc_range",
        ),
        CheckConstraint("volume >= 0", name="non_negative_volume"),
        # Explicit composite index for the common "latest bars for a stock" query.
        # PostgreSQL can scan it backward for ORDER BY timestamp DESC.
        Index("ix_historical_prices_stock_timestamp", "stock_id", "timestamp"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return (
            f"<HistoricalPrice(stock_id={self.stock_id!r}, timestamp="
            f"{self.timestamp!r}, close={self.close!r})>"
        )


class PaperPortfolio(Base):
    """Single-user simulated portfolio and its available cash."""

    __tablename__ = "paper_portfolios"

    id: Mapped[int] = mc(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mc(String(48), unique=True, nullable=False)
    currency: Mapped[str] = mc(String(3), default="USD", server_default="USD", nullable=False)
    starting_cash: Mapped[Decimal] = mc(Numeric(20, 4), nullable=False)
    cash: Mapped[Decimal] = mc(Numeric(20, 4), nullable=False)
    created_at: Mapped[datetime] = mc(
        DateTimeUTC(), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mc(
        DateTimeUTC(), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    __table_args__ = (
        CheckConstraint("starting_cash > 0", name="positive_starting_cash"),
        CheckConstraint("cash >= 0", name="non_negative_cash"),
    )


class PaperPosition(Base):
    """Open simulated position, unique per portfolio and stock."""

    __tablename__ = "paper_positions"

    id: Mapped[int] = mc(Integer, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mc(ForeignKey("paper_portfolios.id", ondelete="CASCADE"), index=True)
    stock_id: Mapped[int] = mc(ForeignKey("stocks.id", ondelete="CASCADE"), index=True)
    quantity: Mapped[Decimal] = mc(Numeric(20, 8), nullable=False)
    average_entry_price: Mapped[Decimal] = mc(Numeric(20, 8), nullable=False)
    stop_loss: Mapped[Decimal] = mc(Numeric(20, 8), nullable=False)
    take_profit: Mapped[Decimal | None] = mc(Numeric(20, 8), nullable=True)

    __table_args__ = (
        UniqueConstraint("portfolio_id", "stock_id", name="uq_paper_position_stock"),
        CheckConstraint("quantity > 0", name="positive_position_quantity"),
        CheckConstraint("average_entry_price > 0", name="positive_position_price"),
        CheckConstraint("stop_loss > 0", name="positive_position_stop"),
    )


class PaperOrder(Base):
    """Idempotent paper order and its simulated fill or rejection."""

    __tablename__ = "paper_orders"

    id: Mapped[int] = mc(Integer, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mc(ForeignKey("paper_portfolios.id", ondelete="CASCADE"), index=True)
    stock_id: Mapped[int] = mc(ForeignKey("stocks.id", ondelete="CASCADE"), index=True)
    idempotency_key: Mapped[str] = mc(String(64), unique=True, nullable=False)
    side: Mapped[str] = mc(String(4), nullable=False)
    status: Mapped[str] = mc(String(10), nullable=False)
    quantity: Mapped[Decimal] = mc(Numeric(20, 8), nullable=False)
    execution_price: Mapped[Decimal] = mc(Numeric(20, 8), nullable=False)
    fee: Mapped[Decimal] = mc(Numeric(20, 8), nullable=False, default=Decimal("0"), server_default="0")
    stop_loss: Mapped[Decimal | None] = mc(Numeric(20, 8), nullable=True)
    take_profit: Mapped[Decimal | None] = mc(Numeric(20, 8), nullable=True)
    realized_pnl: Mapped[Decimal] = mc(Numeric(20, 4), nullable=False, default=Decimal("0"))
    rejection_reason: Mapped[str | None] = mc(Text, nullable=True)
    created_at: Mapped[datetime] = mc(DateTimeUTC(), index=True, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        CheckConstraint("side IN ('BUY', 'SELL')", name="valid_paper_order_side"),
        CheckConstraint("status IN ('FILLED', 'REJECTED')", name="valid_paper_order_status"),
        CheckConstraint("execution_price > 0", name="positive_paper_order_price"),
        CheckConstraint("quantity >= 0", name="non_negative_paper_order_quantity"),
        CheckConstraint(
            "status = 'REJECTED' OR quantity > 0",
            name="positive_filled_order_quantity",
        ),
        CheckConstraint(
            "status = 'REJECTED' OR side = 'SELL' OR stop_loss IS NOT NULL",
            name="paper_buy_requires_stop",
        ),
        Index("ix_paper_orders_portfolio_created_at", "portfolio_id", "created_at"),
    )


class PaperLimitOrder(Base):
    """A resting limit instruction, separate from its executed paper orders."""

    __tablename__ = "paper_limit_orders"

    id: Mapped[int] = mc(Integer, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mc(ForeignKey("paper_portfolios.id", ondelete="CASCADE"), index=True)
    stock_id: Mapped[int] = mc(ForeignKey("stocks.id", ondelete="CASCADE"), index=True)
    client_key: Mapped[str] = mc(String(64), nullable=False)
    side: Mapped[str] = mc(String(4), nullable=False)
    status: Mapped[str] = mc(String(10), nullable=False, default="OPEN")
    quantity: Mapped[Decimal] = mc(Numeric(20, 8), nullable=False)
    filled_quantity: Mapped[Decimal] = mc(Numeric(20, 8), nullable=False, default=Decimal("0"))
    limit_price: Mapped[Decimal] = mc(Numeric(20, 8), nullable=False)
    stop_loss: Mapped[Decimal | None] = mc(Numeric(20, 8), nullable=True)
    take_profit: Mapped[Decimal | None] = mc(Numeric(20, 8), nullable=True)
    created_at: Mapped[datetime] = mc(DateTimeUTC(), default=lambda: datetime.now(timezone.utc), nullable=False)
    reason: Mapped[str | None] = mc(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("portfolio_id", "client_key", name="uq_paper_limit_client_key"),
        CheckConstraint("side IN ('BUY', 'SELL')", name="valid_paper_limit_side"),
        CheckConstraint("status IN ('OPEN', 'PARTIAL', 'FILLED', 'CANCELLED', 'REJECTED')", name="valid_paper_limit_status"),
        CheckConstraint("quantity > 0 AND filled_quantity >= 0 AND filled_quantity <= quantity", name="valid_paper_limit_quantity"),
        CheckConstraint("limit_price > 0", name="positive_paper_limit_price"),
    )


class PaperLimitExecution(Base):
    """Link a limit instruction to each fill and the bar that supplied liquidity."""

    __tablename__ = "paper_limit_executions"

    id: Mapped[int] = mc(Integer, primary_key=True, autoincrement=True)
    limit_order_id: Mapped[int] = mc(ForeignKey("paper_limit_orders.id", ondelete="CASCADE"), index=True)
    paper_order_id: Mapped[int] = mc(ForeignKey("paper_orders.id", ondelete="CASCADE"), unique=True)
    bar_timestamp: Mapped[datetime] = mc(DateTimeUTC(), nullable=False)
    quantity: Mapped[Decimal] = mc(Numeric(20, 8), nullable=False)
    __table_args__ = (
        UniqueConstraint("limit_order_id", "bar_timestamp", name="uq_paper_limit_bar"),
    )


class Alert(Base):
    """A persisted operational or trading alert for the dashboard."""

    __tablename__ = "alerts"

    id: Mapped[int] = mc(Integer, primary_key=True, autoincrement=True)
    severity: Mapped[str] = mc(String(10), nullable=False)
    category: Mapped[str] = mc(String(32), nullable=False)
    message: Mapped[str] = mc(Text, nullable=False)
    ticker: Mapped[str | None] = mc(String(12), nullable=True)
    payload: Mapped[str | None] = mc(Text, nullable=True)
    acknowledged: Mapped[bool] = mc(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mc(
        DateTimeUTC(), index=True, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "severity IN ('INFO', 'WARNING', 'CRITICAL')",
            name="valid_alert_severity",
        ),
        Index("ix_alerts_acknowledged_created_at", "acknowledged", "created_at"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return f"<Alert(severity={self.severity!r}, category={self.category!r})>"


class AnalysisSignal(Base):
    """A single method's buy/hold/sell signal for a ticker at a point in time.

    One row per (stock, method, generated_at). The ensemble aggregator writes a
    row per analysis method (technical, fundamental, sentiment, macro, ml,
    order_flow) so the frontend can show how each method voted and the stored
    signals power automatic execution + the daily Telegram report.
    """

    __tablename__ = "analysis_signals"

    id: Mapped[int] = mc(Integer, primary_key=True, autoincrement=True)
    stock_id: Mapped[int] = mc(
        ForeignKey("stocks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ticker: Mapped[str] = mc(String(12), index=True, nullable=False)
    method: Mapped[str] = mc(String(32), nullable=False, index=True)
    signal: Mapped[str] = mc(String(8), nullable=False)  # BUY / HOLD / SELL
    confidence: Mapped[float | None] = mc(Float, nullable=True)
    price_at_signal: Mapped[float | None] = mc(Float, nullable=True)
    generated_at: Mapped[datetime] = mc(
        DateTimeUTC(), index=True, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    payload: Mapped[str | None] = mc(Text, nullable=True)  # method-specific evidence (JSON)

    __table_args__ = (
        CheckConstraint("signal IN ('BUY', 'HOLD', 'SELL')", name="valid_analysis_signal"),
        Index("ix_analysis_signals_ticker_generated_at", "ticker", "generated_at"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return (
            f"<AnalysisSignal(ticker={self.ticker!r}, method={self.method!r}, "
            f"signal={self.signal!r})>"
        )
