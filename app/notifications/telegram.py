"""Telegram notifier using the Bot API sendMessage endpoint.

Delivery is best-effort and never raises: network failures are logged so a
down Telegram bot cannot break the trading path.
"""

from __future__ import annotations

import logging
import re

import httpx

TELEGRAM_API = "https://api.telegram.org/bot{bot_token}/sendMessage"

# MarkdownV2 reserved characters that must be escaped in message text.
_MARKDOWNV2_ESCAPE = re.compile(r"([_*\[\]()~`>#+\-=|{}.!])")

logger = logging.getLogger(__name__)


class TelegramNotifier:
    def __init__(self, *, bot_token: str, chat_id: str) -> None:
        if not bot_token:
            raise ValueError("bot_token is required")
        if not chat_id:
            raise ValueError("chat_id is required")
        self.bot_token = bot_token
        self.chat_id = chat_id

    @staticmethod
    def escape(text: str) -> str:
        """Escape MarkdownV2 reserved characters so the message renders safely."""
        return _MARKDOWNV2_ESCAPE.sub(r"\\\1", text)

    def send_message(self, text: str, *, parse_mode: str = "MarkdownV2") -> bool:
        """Send a text message to the configured chat. Returns True on success."""
        url = TELEGRAM_API.format(bot_token=self.bot_token)
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": parse_mode,
        }
        try:
            response = httpx.post(url, json=payload, timeout=10.0)
            response.raise_for_status()
            return True
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Telegram message delivery failed: %s", exc)
            return False
