"""Alert persistence and optional webhook fan-out.

Alerts are always written to the database so the dashboard can show a durable
history.  External delivery (Slack, Discord, or any JSON webhook) happens only
when ``ALERT_WEBHOOK_URL`` is configured and never blocks the trading path.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.models import Alert

logger = logging.getLogger(__name__)

VALID_SEVERITIES = {"INFO", "WARNING", "CRITICAL"}


class AlertService:
    def __init__(self, session: Session, *, settings: Settings | None = None) -> None:
        self.session = session
        self.settings = settings or get_settings()

    def create(
        self,
        *,
        severity: str,
        category: str,
        message: str,
        ticker: str | None = None,
        payload: dict[str, Any] | None = None,
        notify: bool = True,
    ) -> dict[str, Any]:
        severity = severity.upper()
        if severity not in VALID_SEVERITIES:
            raise ValueError(f"severity must be one of {sorted(VALID_SEVERITIES)}")
        alert = Alert(
            severity=severity,
            category=category[:32],
            message=message,
            ticker=ticker.upper() if ticker else None,
            payload=json.dumps(payload, default=str) if payload else None,
            acknowledged=False,
        )
        self.session.add(alert)
        self.session.flush()
        if notify and self.settings.alerts_enabled:
            self._send_webhook(alert)
        return self.serialize(alert)

    def list_alerts(
        self, *, limit: int = 100, acknowledged: bool | None = None
    ) -> list[dict[str, Any]]:
        stmt = select(Alert).order_by(Alert.created_at.desc(), Alert.id.desc())
        if acknowledged is not None:
            stmt = stmt.where(Alert.acknowledged == acknowledged)
        stmt = stmt.limit(limit)
        return [self.serialize(alert) for alert in self.session.scalars(stmt)]

    def acknowledge(self, alert_id: int) -> dict[str, Any] | None:
        alert = self.session.get(Alert, alert_id)
        if alert is None:
            return None
        alert.acknowledged = True
        self.session.flush()
        return self.serialize(alert)

    @staticmethod
    def serialize(alert: Alert) -> dict[str, Any]:
        payload: Any = None
        if alert.payload:
            try:
                payload = json.loads(alert.payload)
            except ValueError:
                payload = alert.payload
        return {
            "id": alert.id,
            "severity": alert.severity,
            "category": alert.category,
            "message": alert.message,
            "ticker": alert.ticker,
            "payload": payload,
            "acknowledged": alert.acknowledged,
            "created_at": alert.created_at.isoformat() if alert.created_at else None,
        }

    def _send_webhook(self, alert: Alert) -> None:
        url = self.settings.alert_webhook_url
        if not url:
            return
        body = {
            "severity": alert.severity,
            "category": alert.category,
            "message": alert.message,
            "ticker": alert.ticker,
            "payload": json.loads(alert.payload) if alert.payload else None,
        }
        try:
            response = httpx.post(url, json=body, timeout=5.0)
            response.raise_for_status()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Alert webhook delivery failed: %s", exc)
