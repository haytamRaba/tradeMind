"""Persisted alert service and API tests."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.alerts.service import AlertService
from app.config import Settings
from app.database.session import get_db
from app.main import app

client = TestClient(app)


def service(session, **overrides) -> AlertService:
    settings = Settings(**{"alerts_enabled": False, **overrides})
    return AlertService(session, settings=settings)


def test_create_list_filter_and_acknowledge_alerts(db_session):
    alerts = service(db_session)
    first = alerts.create(
        severity="WARNING",
        category="risk",
        message="Exposure limit reached",
        ticker="msft",
        payload={"limit": 0.5},
    )
    second = alerts.create(
        severity="INFO",
        category="research",
        message="Research completed",
        ticker="AAPL",
    )

    assert first["severity"] == "WARNING"
    assert first["ticker"] == "MSFT"
    assert first["payload"] == {"limit": 0.5}
    assert first["acknowledged"] is False

    assert [item["id"] for item in alerts.list_alerts()] == [second["id"], first["id"]]
    assert [item["id"] for item in alerts.list_alerts(acknowledged=False)] == [
        second["id"],
        first["id"],
    ]

    acknowledged = alerts.acknowledge(first["id"])
    assert acknowledged is not None
    assert acknowledged["acknowledged"] is True
    assert [item["id"] for item in alerts.list_alerts(acknowledged=True)] == [first["id"]]
    assert alerts.acknowledge(999_999) is None


def test_alert_severity_is_validated(db_session):
    with pytest.raises(ValueError, match="severity"):
        service(db_session).create(
            severity="EMERGENCY", category="risk", message="invalid"
        )


def test_webhook_failure_cannot_block_alert_persistence(db_session, monkeypatch):
    def fail(*args, **kwargs):
        raise httpx.ConnectError("webhook unavailable")

    monkeypatch.setattr("app.alerts.service.httpx.post", fail)
    alerts = service(
        db_session,
        alerts_enabled=True,
        alert_webhook_url="https://example.invalid/webhook",
    )

    created = alerts.create(
        severity="CRITICAL", category="execution", message="Broker offline"
    )

    assert created["id"] is not None
    assert len(alerts.list_alerts()) == 1
    assert alerts.settings.alert_webhook_url == "https://example.invalid/webhook"


def test_alerts_api_lists_and_acknowledges(db_session):
    AlertService(db_session, settings=Settings(alerts_enabled=False)).create(
        severity="INFO", category="test", message="API alert", ticker="MSFT"
    )
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        listing = client.get("/api/v1/alerts?acknowledged=false")
        assert listing.status_code == 200
        body = listing.json()
        assert len(body) == 1
        assert body[0]["message"] == "API alert"

        acknowledged = client.post(f"/api/v1/alerts/{body[0]['id']}/acknowledge")
        assert acknowledged.status_code == 200
        assert acknowledged.json()["acknowledged"] is True

        assert client.post("/api/v1/alerts/999999/acknowledge").status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)
