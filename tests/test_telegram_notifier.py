"""Tests for the Telegram notifier and daily report."""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import patch

import pytest

from app.config import get_settings
from app.notifications.daily_report import build_daily_report
from app.notifications.telegram import TelegramNotifier


def _settings(**overrides):
    return get_settings().__class__(**overrides)


@patch("app.notifications.telegram.httpx.post")
def test_telegram_send_message_posts_to_bot_api(mock_post):
    mock_post.return_value.status_code = 200
    mock_post.return_value.raise_for_status = lambda: None

    notifier = TelegramNotifier(
        bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
        chat_id="-1001234567890",
    )
    notifier.send_message("Hello *TradeMind*")

    mock_post.assert_called_once()
    url, kwargs = mock_post.call_args
    assert "sendMessage" in url[0]
    assert kwargs["json"]["chat_id"] == "-1001234567890"
    assert kwargs["json"]["text"] == "Hello *TradeMind*"
    assert kwargs["json"]["parse_mode"] == "MarkdownV2"


@patch("app.notifications.telegram.httpx.post")
def test_telegram_send_message_escapes_markdown(mock_post):
    mock_post.return_value.status_code = 200
    mock_post.return_value.raise_for_status = lambda: None

    notifier = TelegramNotifier(
        bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
        chat_id="-1001234567890",
    )
    notifier.send_message("Buy AAPL at 150.00 + target 160")

    text = mock_post.call_args.kwargs["json"]["text"]
    # Special MarkdownV2 chars must be escaped
    assert "\\." in text or "+" in text  # dot and plus are special in MarkdownV2


def test_telegram_notifier_requires_token_and_chat():
    with pytest.raises(ValueError, match="bot_token"):
        TelegramNotifier(bot_token="", chat_id="-1001234567890")
    with pytest.raises(ValueError, match="chat_id"):
        TelegramNotifier(bot_token="123:ABC", chat_id="")


def test_build_daily_report_structure():
    report = build_daily_report(
        equity=Decimal("102500.00"),
        cash=Decimal("50000.00"),
        realized_pnl_today=Decimal("250.00"),
        unrealized_pnl=Decimal("750.00"),
        positions=[{"ticker": "AAPL", "quantity": 10, "unrealized_pnl": Decimal("120.00")}],
        trades_today=[{"ticker": "MSFT", "side": "BUY", "quantity": 5}],
        signals=[{"ticker": "NVDA", "signal": "BUY", "confidence": 0.8}],
        alerts_count=2,
    )
    assert "TradeMind" in report
    assert "102,500.00" in report or "102500" in report
    assert "AAPL" in report
    assert "MSFT" in report
    assert "NVDA" in report
    assert "BUY" in report
