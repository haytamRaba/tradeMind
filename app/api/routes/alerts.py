"""Alert history endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.alerts.service import AlertService
from app.api.schemas.alerts import AlertResponse
from app.database.session import get_db

router = APIRouter()


@router.get("/alerts", response_model=list[AlertResponse], tags=["alerts"])
def list_alerts(
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    acknowledged: Annotated[bool | None, Query()] = None,
    session: Session = Depends(get_db),
) -> list[dict]:
    return AlertService(session).list_alerts(limit=limit, acknowledged=acknowledged)


@router.post(
    "/alerts/{alert_id}/acknowledge",
    response_model=AlertResponse,
    tags=["alerts"],
)
def acknowledge_alert(
    alert_id: int,
    session: Session = Depends(get_db),
) -> dict:
    result = AlertService(session).acknowledge(alert_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return result
