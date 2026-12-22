from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.config import Settings
from app.database.models import HistoricalPrice, PaperLimitOrder
from app.database.repositories import HistoricalPriceRepository, StockRepository
from app.execution.limit_orders import LimitOrderService
from app.execution.paper_trading import PaperTradingService


def setup_orders(session):
    stock = StockRepository(session).create_or_get(
        "MSFT", name="Microsoft", exchange="TEST", sector="Technology", currency="USD", country="US"
    )
    paper = PaperTradingService(session, settings=Settings(
        paper_initial_cash=10_000, paper_spread_bps=0, paper_slippage_bps=0, paper_fee_bps=0
    ))
    paper.create_portfolio("test", 10_000)
    return stock, paper, LimitOrderService(paper, participation=Decimal("0.02"))


def add_bar(session, stock, timestamp, price=90, volume=100):
    HistoricalPriceRepository(session).create_or_update_all([HistoricalPrice(
        stock_id=stock.id, timestamp=timestamp, open=price, high=price + 1,
        low=price - 1, close=price, volume=volume, source="test",
    )])


def submit(service, key="first", quantity=4):
    result = service.submit(
        portfolio="test", ticker="MSFT", side="BUY", quantity=Decimal(quantity),
        limit_price=Decimal("95"), stop_loss=Decimal("80"), take_profit=Decimal("110"),
        client_key=key,
    )
    order = service.session.get(PaperLimitOrder, result["id"])
    order.created_at = datetime.now(timezone.utc) - timedelta(days=3)
    service.session.flush()
    return result


def test_partial_fills_share_bar_liquidity_and_replays_do_not_fill_twice(db_session):
    stock, paper, service = setup_orders(db_session)
    first = submit(service)
    second = submit(service, key="second")
    assert submit(service)["id"] == first["id"]
    now = datetime.now(timezone.utc)
    add_bar(db_session, stock, now - timedelta(days=4))
    assert service.match("test", first["id"])["filled_quantity"] == 0
    add_bar(db_session, stock, now - timedelta(days=2))
    partial = service.match("test", first["id"])
    assert partial["status"] == "PARTIAL"
    assert partial["filled_quantity"] == 2
    assert service.match("test", first["id"])["filled_quantity"] == 2
    assert service.match("test", second["id"])["filled_quantity"] == 0
    add_bar(db_session, stock, now - timedelta(days=1))
    assert service.match("test", first["id"])["status"] == "FILLED"
    assert paper.get_portfolio("test")["positions"][0]["quantity"] == 4
    assert service.cancel("test", second["id"])["status"] == "CANCELLED"
    assert service.match("test", second["id"])["filled_quantity"] == 0


def test_limit_price_and_client_key_are_enforced(db_session):
    stock, _, service = setup_orders(db_session)
    order = submit(service)
    with pytest.raises(ValueError, match="different limit order"):
        submit(service, quantity=3)
    add_bar(db_session, stock, datetime.now(timezone.utc) - timedelta(days=1), price=100)
    assert service.match("test", order["id"])["status"] == "OPEN"
    with pytest.raises(ValueError, match="does not exist"):
        service.cancel("another", order["id"])
