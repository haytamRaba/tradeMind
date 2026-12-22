from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import pandas as pd
from fastapi.testclient import TestClient

from app.agents.debate.agent import build_debate
from app.agents.rationale.agent import deterministic_rationale
from app.agents.research_agent.nodes import build_research_report
from app.agents.shared.structured import StructuredNarrator
from app.api.dependencies import (
    get_debate_agent,
    get_rationale_agent,
    get_research_agent,
    get_structured_narrator,
    get_trading_agent,
)
from app.config import Settings
from app.main import app


def _report():
    index = pd.date_range("2025-01-01", periods=80, freq="D", tz="UTC")
    bars = [
        {
            "timestamp": stamp.isoformat(),
            "open": 100 + i,
            "high": 102 + i,
            "low": 99 + i,
            "close": 101 + i,
            "volume": 100_000,
        }
        for i, stamp in enumerate(index)
    ]
    return build_research_report("MSFT", bars, [])


def test_demo_request_in_teacher_mode_only_returns_a_plan():
    report = _report()
    research = Mock()
    research.run.return_value = report
    rationale = Mock()
    rationale.from_report.return_value = deterministic_rationale(report)
    debate = Mock()
    debate.from_report.return_value = build_debate(report)
    trading = Mock()
    trading.list_portfolios.return_value = [{"name": "demo-abcdef0123456789"}]
    trading.market_data.provider.fetch_latest.return_value = {"close": 10.1}
    trading.paper_trading.stocks.get_by_symbol.return_value = SimpleNamespace(currency="USD")
    narrator = Mock(spec=StructuredNarrator)
    narrator.request_json.return_value = None

    app.dependency_overrides[get_research_agent] = lambda: research
    app.dependency_overrides[get_rationale_agent] = lambda: rationale
    app.dependency_overrides[get_debate_agent] = lambda: debate
    app.dependency_overrides[get_trading_agent] = lambda: trading
    app.dependency_overrides[get_structured_narrator] = lambda: narrator
    try:
        response = TestClient(app).post(
            "/api/v1/demo/accounts/abcdef0123456789/process",
            json={"ticker": "msft", "request": "Explain the risk and setup"},
        )
    finally:
        for dependency in (
            get_research_agent,
            get_rationale_agent,
            get_debate_agent,
            get_trading_agent,
            get_structured_narrator,
        ):
            app.dependency_overrides.pop(dependency, None)

    assert response.status_code == 200
    payload = response.json()
    assert payload["ticker"] == "MSFT"
    assert payload["mode"] == "teacher"
    assert payload["price_mad"] == round(report.latest_price * 10.1, 2)
    assert payload["execution"] is None
    assert payload["review"]["evidence"]
    trading.execute.assert_not_called()


def test_demo_account_id_is_validated_before_portfolio_lookup():
    response = TestClient(app).get("/api/v1/demo/accounts/not-a-random-account")
    assert response.status_code == 422


def test_demo_routes_are_registered_in_openapi():
    paths = TestClient(app).get("/openapi.json").json()["paths"]
    assert "/api/v1/demo/accounts/{account_id}/initialize" in paths
    assert "/api/v1/demo/accounts/{account_id}/process" in paths


def test_demo_account_is_created_with_ten_thousand_mad_by_default():
    trading = Mock()
    trading.list_portfolios.return_value = []
    trading.get_portfolio.return_value = {
        "name": "demo-abcdef0123456789",
        "starting_cash": 10_000,
        "cash": 10_000,
        "equity": 10_000,
        "market_exposure": 0,
        "realized_pnl_today": 0,
        "positions": [],
    }
    app.dependency_overrides[get_trading_agent] = lambda: trading
    try:
        response = TestClient(app).post(
            "/api/v1/demo/accounts/abcdef0123456789/initialize", json={}
        )
    finally:
        app.dependency_overrides.pop(get_trading_agent, None)

    assert response.status_code == 200
    assert response.json()["currency"] == "MAD"
    assert response.json()["starting_balance"] == 10_000
    trading.create_portfolio.assert_called_once_with("demo-abcdef0123456789", 10_000, currency="MAD")


def test_demo_monitor_needs_activation_or_teacher_validation():
    trading = Mock()
    app.dependency_overrides[get_trading_agent] = lambda: trading
    try:
        inactive = TestClient(app).post(
            "/api/v1/demo/accounts/abcdef0123456789/monitor",
            json={"mode": "automatic", "active": False},
        )
        teacher = TestClient(app).post(
            "/api/v1/demo/accounts/abcdef0123456789/monitor", json={"mode": "teacher"}
        )
    finally:
        app.dependency_overrides.pop(get_trading_agent, None)
    assert inactive.status_code == 409
    assert teacher.status_code == 409


def test_validated_teacher_plan_submits_only_mad_converted_paper_prices():
    report = _report()
    research = Mock()
    research.run.return_value = report
    rationale = Mock()
    rationale.from_report.return_value = deterministic_rationale(report)
    debate = Mock()
    debate.from_report.return_value = build_debate(report)
    paper = Mock()
    paper.settings = Settings()
    paper.stocks.get_by_symbol.return_value = SimpleNamespace(currency="USD")
    paper.portfolios.get_or_create.return_value = SimpleNamespace(id=7)
    paper.orders.list_recent.return_value = []
    trading = Mock()
    trading.list_portfolios.return_value = [{"name": "demo-abcdef0123456789"}]
    trading.market_data.provider.fetch_latest.return_value = {"close": 10.25}
    trading.paper_trading = paper
    trading.execute.return_value = {"ticker": "MSFT", "side": report.signal.value, "status": "FILLED"}
    narrator = Mock(spec=StructuredNarrator)
    narrator.request_json.return_value = None

    app.dependency_overrides[get_research_agent] = lambda: research
    app.dependency_overrides[get_rationale_agent] = lambda: rationale
    app.dependency_overrides[get_debate_agent] = lambda: debate
    app.dependency_overrides[get_trading_agent] = lambda: trading
    app.dependency_overrides[get_structured_narrator] = lambda: narrator
    try:
        response = TestClient(app).post(
            "/api/v1/demo/accounts/abcdef0123456789/process",
            json={
                "ticker": "MSFT",
                "request": "Explain the risk before trading",
                "request_id": "teacher-confirm-001",
                "mode": "teacher",
                "validated": True,
                "policy": {"risk_per_trade_pct": 0.005},
            },
        )
    finally:
        for dependency in (
            get_research_agent,
            get_rationale_agent,
            get_debate_agent,
            get_trading_agent,
            get_structured_narrator,
        ):
            app.dependency_overrides.pop(dependency, None)

    assert response.status_code == 200
    assert response.json()["execution"]["status"] == "FILLED"
    converted_report = trading.execute.call_args.args[0]
    assert converted_report.latest_price == report.latest_price * 10.25
    limits = trading.execute.call_args.kwargs["risk_limits"]
    assert limits.risk_per_trade == Decimal("0.005")
