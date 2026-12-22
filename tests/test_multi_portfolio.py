"""Named paper portfolios and portfolio-scoped execution tests."""

from datetime import datetime, timezone

import pytest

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


def make_service(session) -> PaperTradingService:
    return PaperTradingService(
        session, settings=Settings(paper_spread_bps=0, paper_slippage_bps=0, paper_fee_bps=0, paper_initial_cash=10_000)
    )


def buy(service: PaperTradingService, *, portfolio: str, key: str):
    return service.execute(
        ticker="MSFT",
        signal=TradeSignal.BUY,
        entry_price=100,
        stop_loss=90,
        take_profit=130,
        idempotency_key=key,
        portfolio=portfolio,
    )


def test_named_portfolios_keep_cash_positions_and_orders_separate(db_session):
    add_stock_and_bar(db_session)
    service = make_service(db_session)

    assert buy(service, portfolio="alpha", key="alpha-buy")["status"] == "FILLED"

    default = service.get_portfolio()
    alpha = service.get_portfolio("alpha")

    assert default["cash"] == 10_000
    assert default["positions"] == []
    assert alpha["cash"] == 9_000
    assert [position["ticker"] for position in alpha["positions"]] == ["MSFT"]
    assert service.get_orders(portfolio="default") == []
    assert len(service.get_orders(portfolio="alpha")) == 1

    names = {item["name"] for item in service.list_portfolios()}
    assert {"default", "alpha"}.issubset(names)


def test_create_portfolio_validates_names_and_starting_cash(db_session):
    service = make_service(db_session)

    created = service.create_portfolio("growth", 5_000)
    assert created["name"] == "growth"
    assert created["starting_cash"] == 5_000

    with pytest.raises(ValueError):
        service.create_portfolio("growth", 1_000)
    with pytest.raises(ValueError):
        service.create_portfolio("", 1_000)


def test_protective_monitoring_only_touches_the_selected_portfolio(db_session):
    add_stock_and_bar(db_session)
    service = make_service(db_session)
    buy(service, portfolio="alpha", key="alpha-buy")
    add_stock_and_bar(
        db_session,
        timestamp=datetime(2025, 1, 2, tzinfo=timezone.utc),
        price=80,
    )

    assert service.monitor_protective_levels(portfolio="default") == []

    exits = service.monitor_protective_levels(portfolio="alpha")

    assert len(exits) == 1
    assert exits[0]["ticker"] == "MSFT"
    assert "stop" in exits[0]["message"].lower()
    assert service.get_portfolio("alpha")["positions"] == []
    assert service.get_orders(portfolio="default") == []
    assert len(service.get_orders(portfolio="alpha")) == 2
