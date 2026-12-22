from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

from app.config import Settings
from app.database.models import HistoricalPrice
from app.database.repositories import HistoricalPriceRepository, StockRepository
from app.execution.paper_trading import PaperTradingService
from app.strategies.base import TradeSignal


def add_stock_and_bar(session, *, ticker="MSFT", timestamp=None, price=100):
    stock = StockRepository(session).create_or_get(
        ticker,
        name=ticker,
        exchange="TEST",
        sector="Technology",
        currency="USD",
        country="US",
    )
    timestamp = timestamp or datetime(2025, 1, 1, tzinfo=timezone.utc)
    bar = HistoricalPrice(
        stock_id=stock.id,
        timestamp=timestamp,
        open=price,
        high=price + 1,
        low=price - 1,
        close=price,
        volume=100_000,
        source="test",
    )
    HistoricalPriceRepository(session).create_or_update_all([bar])
    return stock


def service(session, **overrides):
    settings = Settings(paper_spread_bps=0, paper_slippage_bps=0, paper_fee_bps=0, paper_initial_cash=10_000, **overrides)
    return PaperTradingService(session, settings=settings)


def buy(trader, key="buy-1"):
    return trader.execute(
        ticker="MSFT",
        signal=TradeSignal.BUY,
        entry_price=100,
        stop_loss=90,
        take_profit=130,
        idempotency_key=key,
    )


def test_paper_buy_sizes_position_and_replays_idempotently(db_session):
    add_stock_and_bar(db_session)
    trader = service(db_session)
    order = buy(trader)
    replay = buy(trader)
    portfolio = trader.get_portfolio()

    assert order["status"] == "FILLED"
    assert order["quantity"] == Decimal("10.00000000")
    assert replay["replayed"] is True
    assert replay["order_id"] == order["order_id"]
    assert portfolio["cash"] == Decimal("9000.0000")
    assert portfolio["positions"][0]["stop_loss"] == Decimal("90.00000000")


def test_paper_sell_closes_position_and_records_realized_pnl(db_session):
    add_stock_and_bar(db_session)
    trader = service(db_session)
    buy(trader)
    sell = trader.execute(
        ticker="MSFT",
        signal=TradeSignal.SELL,
        entry_price=120,
        stop_loss=None,
        take_profit=None,
        idempotency_key="sell-1",
    )

    assert sell["status"] == "FILLED"
    assert sell["realized_pnl"] == Decimal("200.0000")
    assert trader.get_portfolio()["positions"] == []
    assert trader.get_portfolio()["cash"] == Decimal("10200.0000")


def test_buy_without_stop_loss_is_persistently_rejected(db_session):
    add_stock_and_bar(db_session)
    result = service(db_session).execute(
        ticker="MSFT",
        signal=TradeSignal.BUY,
        entry_price=100,
        stop_loss=None,
        take_profit=None,
        idempotency_key="missing-stop",
    )
    assert result["status"] == "REJECTED"
    assert "stop loss" in result["message"].lower()


def test_daily_loss_limit_blocks_new_buys_but_keeps_audit(db_session):
    add_stock_and_bar(db_session)
    trader = service(db_session)
    buy(trader)
    trader.execute(
        ticker="MSFT",
        signal=TradeSignal.SELL,
        entry_price=40,
        stop_loss=None,
        take_profit=None,
        idempotency_key="large-loss",
    )
    rejected = buy(trader, key="after-loss")
    assert rejected["status"] == "REJECTED"
    assert "daily loss limit" in rejected["message"].lower()


def test_protective_stop_closes_position_at_latest_stored_bar(db_session):
    add_stock_and_bar(db_session)
    trader = service(db_session)
    buy(trader)
    add_stock_and_bar(
        db_session,
        timestamp=datetime(2025, 1, 2, tzinfo=timezone.utc),
        price=88,
    )

    exits = trader.monitor_protective_levels()

    assert len(exits) == 1
    assert "stop crossed" in exits[0]["message"].lower()
    assert trader.get_portfolio()["positions"] == []


def test_mad_portfolio_converts_prices_and_marks_without_double_conversion(db_session):
    add_stock_and_bar(db_session, price=10)
    provider = SimpleNamespace(fetch_latest=lambda symbol: {"close": 10})
    trader = PaperTradingService(
        db_session, settings=Settings(paper_spread_bps=0, paper_slippage_bps=0, paper_fee_bps=0, paper_initial_cash=10_000), fx_provider=provider
    )
    trader.create_portfolio("demo-test", 10_000, currency="MAD")
    order = trader.execute(
        ticker="MSFT", signal=TradeSignal.BUY, entry_price=10, stop_loss=9,
        take_profit=13, idempotency_key="mad-buy", portfolio="demo-test",
    )
    assert order["quantity"] == Decimal("10")
    assert trader.get_portfolio("demo-test")["cash"] == Decimal("9000")

    add_stock_and_bar(db_session, timestamp=datetime(2025, 1, 2, tzinfo=timezone.utc), price=11)
    provider = SimpleNamespace(fetch_latest=lambda symbol: {"close": 12})
    trader = PaperTradingService(
        db_session, settings=Settings(paper_spread_bps=0, paper_slippage_bps=0, paper_fee_bps=0, paper_initial_cash=10_000), fx_provider=provider
    )
    snapshot = trader.get_portfolio("demo-test")
    assert snapshot["currency"] == "MAD"
    assert snapshot["positions"][0]["latest_price"] == Decimal("132")
    assert snapshot["equity"] == Decimal("10320")
    assert snapshot["unrealized_pnl"] == Decimal("320")
    sell = trader.execute(
        ticker="MSFT", signal=TradeSignal.SELL, entry_price=132, stop_loss=None,
        take_profit=None, idempotency_key="mad-sell", portfolio="demo-test", price_currency="MAD",
    )
    assert sell["realized_pnl"] == Decimal("320")
    assert trader.get_portfolio("demo-test")["cash"] == Decimal("10320")


def test_missing_fx_quote_prevents_order(db_session):
    import pytest

    add_stock_and_bar(db_session, price=10)
    trader = service(db_session)
    trader.create_portfolio("demo-test", 10_000, currency="MAD")
    with pytest.raises(ValueError, match="FX quote is required"):
        trader.execute(
            ticker="MSFT", signal=TradeSignal.BUY, entry_price=10, stop_loss=9,
            take_profit=13, idempotency_key="missing-fx", portfolio="demo-test",
        )
    assert trader.get_portfolio("demo-test")["cash"] == Decimal("10000")


def test_execution_costs_are_included_in_sizing_cash_and_realized_pnl(db_session):
    add_stock_and_bar(db_session)
    trader = PaperTradingService(
        db_session,
        settings=Settings(
            paper_initial_cash=10_000, paper_spread_bps=10,
            paper_slippage_bps=5, paper_fee_bps=5,
        ),
    )
    purchase = buy(trader)
    assert purchase["quantity"] == 9
    assert purchase["execution_price"] == Decimal("100.100")
    assert purchase["fee"] == Decimal("0.45045")
    assert trader.get_portfolio()["positions"][0]["average_entry_price"] == Decimal("100.15005")
    sale = trader.execute(
        ticker="MSFT", signal=TradeSignal.SELL, entry_price=120,
        stop_loss=None, take_profit=None, idempotency_key="cost-sale",
    )
    assert sale["execution_price"] == Decimal("119.880")
    assert sale["fee"] == Decimal("0.53946")
    assert sale["realized_pnl"] == Decimal("177.03009")
    assert trader.get_portfolio()["cash"] == Decimal("10177.0301")
