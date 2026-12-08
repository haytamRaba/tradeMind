"""Tests for the persisted ticker-symbol catalog and its API."""

from fastapi.testclient import TestClient

from app.database.repositories import StockRepository
from app.database.session import get_db
from app.main import app
from app.market_data.symbols import catalog_size, seed_symbol_catalog

client = TestClient(app)


def test_seed_symbol_catalog_is_idempotent(db_session):
    first = seed_symbol_catalog(db_session)
    second = seed_symbol_catalog(db_session)

    assert catalog_size() >= 200
    assert first == catalog_size()
    assert second == 0
    assert StockRepository(db_session).count() == catalog_size()


def test_symbol_search_matches_symbol_and_company_name(db_session):
    seed_symbol_catalog(db_session)
    repository = StockRepository(db_session)

    by_name = repository.search("apple", limit=20)
    by_symbol = repository.search("nvda", limit=20)

    assert any(stock.symbol == "AAPL" for stock in by_name)
    assert [stock.symbol for stock in by_symbol] == ["NVDA"]
    assert repository.search(None, limit=5) == repository.search("", limit=5)


def test_symbols_api_lists_and_syncs_the_catalog(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        sync = client.post("/api/v1/symbols/sync")
        assert sync.status_code == 200
        body = sync.json()
        assert body["inserted"] == catalog_size()
        assert body["total"] >= catalog_size()
        assert body["catalog_size"] == catalog_size()

        response = client.get("/api/v1/symbols?q=micro&limit=20")
        assert response.status_code == 200
        payload = response.json()
        assert payload["count"] == len(payload["symbols"])
        assert any(item["symbol"] == "MSFT" for item in payload["symbols"])
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_openapi_exposes_all_new_route_groups():
    paths = client.get("/openapi.json").json()["paths"]

    for path in (
        "/api/v1/symbols",
        "/api/v1/symbols/sync",
        "/api/v1/backtests/{ticker}",
        "/api/v1/backtests/{ticker}/optimize",
        "/api/v1/portfolios",
        "/api/v1/portfolios/{name}/correlations",
        "/api/v1/portfolios/{name}/risk-parity",
        "/api/v1/portfolios/{name}/rebalance",
        "/api/v1/alerts",
        "/api/v1/agents/rationale/{ticker}",
        "/api/v1/agents/debate/{ticker}",
        "/api/v1/agents/news/sentiment",
        "/api/v1/agents/fundamentals/{ticker}",
        "/api/v1/agents/deep-research/{ticker}",
    ):
        assert path in paths
