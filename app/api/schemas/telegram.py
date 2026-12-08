"""Request and response schemas for the Telegram notifier."""

from __future__ import annotations

from pydantic import BaseModel, Field


class TelegramTestRequest(BaseModel):
    message: str = Field(
        default="*TradeMind* test message \\- notifier is working.",
        max_length=4000,
    )


class TelegramTestResponse(BaseModel):
    ok: bool
    message: str


class TelegramSendReportRequest(BaseModel):
    pass


class TelegramSendReportResponse(BaseModel):
    ok: bool
    message: str
    report_preview: str = ""
