from datetime import datetime, timezone
from decimal import Decimal

from app.config import Settings
from app.database.models import HistoricalPrice
from app.database.repositories import HistoricalPriceRepository, StockRepository
from app.execution.paper_trading import PaperTradingService
from app.portfolio.paper_performance import paper_performance
from app.strategies.base import TradeSignal


def test_performance_uses_closed_sales_and_labels_stale_marks(db_session):
    stock = StockRepository(db_session).create_or_get(
        "MSFT", name="Microsoft", exchange="TEST", sector="Technology", currency="USD", country="US"
    )
    HistoricalPriceRepository(db_session).create_or_update_all([HistoricalPrice(
        stock_id=stock.id, timestamp=datetime(2025, 1, 1, tzinfo=timezone.utc),
        open=100, high=101, low=99, close=100, volume=1000, source="test",
    )])
    paper = PaperTradingService(db_session, settings=Settings(
        paper_initial_cash=10_000, paper_spread_bps=0, paper_slippage_bps=0, paper_fee_bps=0
    ))
    for index, (side, price) in enumerate([
        (TradeSignal.BUY, 100), (TradeSignal.SELL, 120),
        (TradeSignal.BUY, 100), (TradeSignal.SELL, 90), (TradeSignal.BUY, 100),
    ]):
        paper.execute(
            ticker="MSFT", signal=side, entry_price=price,
            stop_loss=90 if side == TradeSignal.BUY else None,
            take_profit=130 if side == TradeSignal.BUY else None, idempotency_key=f"perf-{index}",
        )
    report = paper_performance(paper, "default")
    assert report["closed_sales"] == 2
    assert report["win_rate_pct"] == 50
    assert report["profit_factor"] == 2
    assert report["realized_pnl"] == Decimal("100")
    assert report["realized_curve"][-1]["equity"] == Decimal("10100")
    assert report["realized_max_drawdown_pct"] > 0
    assert report["valuation_warnings"]
