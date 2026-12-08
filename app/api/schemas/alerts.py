"""Response schemas for persisted alerts."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel


class AlertResponse(BaseModel):
    id: int
    severity: Literal["INFO", "WARNING", "CRITICAL"]
    category: str
    message: str
    ticker: str | None = None
    payload: Any = None
    acknowledged: bool
    created_at: str | None = None
