"""Telegram notification API tests."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api.dependencies import get_telegram_notifier, get_trading_agent
from app.api.schemas.telegram import TelegramSendReportRequest
from app.config import Settings
from app.database.session import get_db
from app.main import app

client = TestClient(app)


class FakeNotifier:
    def __init__(self) -> None:
        self.sent: list[str] = []

    def send_message(self, text: str, **kwargs: Any) -> bool:
        self.sent.append(text)
        return True


class FakeAgent:
    def get_portfolio(self, portfolio: str = "default") -> dict[str, Any]:
        return {
            "name": portfolio,
            "starting_cash": 100000,
            "cash": 50000,
            "equity": 102500,
            "market_exposure": 52500,
            "unrealized_pnl": 750,
            "realized_pnl_today": 250,
            "positions": [
                {
                    "ticker": "AAPL",
                    "quantity": 10,
                    "average_entry_price": 150,
                    "stop_loss": 140,
                    "take_profit": 160,
                    "latest_price": 157.5,
                    "market_value": 1575,
                    "unrealized_pnl": 75,
                }
            ],
        }

    def get_orders(self, limit: int = 100, portfolio: str = "default") -> list[dict[str, Any]]:
        return [
            {
                "order_id": 1,
                "ticker": "MSFT",
                "side": "BUY",
                "status": "FILLED",
                "quantity": 5,
                "execution_price": 400,
            }
        ]


def _app_with_notifier(notifier: FakeNotifier | None, agent: FakeAgent | None):
    app.dependency_overrides[get_telegram_notifier] = lambda: notifier
    if agent is not None:
        app.dependency_overrides[get_trading_agent] = lambda: agent


def _clear_overrides():
    app.dependency_overrides.pop(get_telegram_notifier, None)
    app.dependency_overrides.pop(get_trading_agent, None)
    app.dependency_overrides.pop(get_db, None)


def test_telegram_test_returns_503_when_not_configured():
    _app_with_notifier(None, None)
    try:
        resp = client.post(
            "/api/v1/telegram/test",
            json={"message": "hello"},
        )
        assert resp.status_code == 503
        assert "not configured" in resp.json()["detail"]
    finally:
        _clear_overrides()


def test_telegram_send_report_returns_503_when_not_configured():
    _app_with_notifier(None, None)
    try:
        resp = client.post("/api/v1/telegram/send-report", json={})
        assert resp.status_code == 503
        assert "not configured" in resp.json()["detail"]
    finally:
        _clear_overrides()


def test_telegram_test_sends_message():
    notifier = FakeNotifier()
    _app_with_notifier(notifier, None)
    try:
        resp = client.post(
            "/api/v1/telegram/test",
            json={"message": "Hello *TradeMind*"},
        )
        assert resp.status_code == 200
        assert resp.json()["ok"] is True
        assert notifier.sent == ["Hello *TradeMind*"]
    finally:
        _clear_overrides()


def test_telegram_send_report_builds_and_sends(db_session):
    notifier = FakeNotifier()
    agent = FakeAgent()
    app.dependency_overrides[get_db] = lambda: db_session
    _app_with_notifier(notifier, agent)
    try:
        resp = client.post("/api/v1/telegram/send-report", json={})
        assert resp.status_code == 200
        body = resp.json()
        assert body["ok"] is True
        assert "Daily report sent" in body["message"]
        assert len(notifier.sent) == 1
        text = notifier.sent[0]
        assert "*TradeMind Daily Report*" in text
        assert "AAPL" in text
        assert "MSFT" in text
    finally:
        _clear_overrides()


def test_settings_expose_telegram_fields():
    settings = Settings(
        telegram_bot_token="123:ABC",
        telegram_chat_id="-1001234567890",
    )
    assert settings.telegram_bot_token == "123:ABC"
    assert settings.telegram_chat_id == "-1001234567890"
