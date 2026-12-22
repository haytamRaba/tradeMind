from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.config import Settings
from app.execution.casablanca import CASABLANCA, session_allows, validate_execution


def local(day, hour, minute):
    return datetime.fromisoformat(f"{day}T{hour:02}:{minute:02}:00").replace(tzinfo=CASABLANCA)


def settings():
    return Settings(
        casa_trading_calendar={"2026-12-22": "regular", "2026-12-23": "ramadan", "2026-12-24": "closed"},
        casa_trading_groups={"ATW": "01", "TEST": "03", "OTHER": "05"},
        casa_price_bands={"2026-12-22": {"ATW": (90, 110)}},
    )


def test_continuous_sessions_require_verified_calendar_and_group():
    config = settings()
    assert session_allows(ticker="ATW", timestamp=local("2026-12-22", 10, 0), settings=config)
    assert not session_allows(ticker="ATW", timestamp=local("2026-12-22", 9, 31), settings=config)
    assert not session_allows(ticker="ATW", timestamp=local("2026-12-23", 9, 59), settings=config)
    assert session_allows(ticker="ATW", timestamp=local("2026-12-23", 10, 3), settings=config)
    assert not session_allows(ticker="ATW", timestamp=local("2026-12-24", 10, 0), settings=config)
    assert not session_allows(ticker="ATW", timestamp=local("2026-12-25", 10, 0), settings=config)
    assert not session_allows(ticker="UNKNOWN", timestamp=local("2026-12-22", 10, 0), settings=config)


def test_fixing_requires_an_identified_auction_print():
    stamp = local("2026-12-22", 14, 31)
    assert not session_allows(ticker="TEST", timestamp=stamp, settings=settings())
    assert session_allows(ticker="TEST", timestamp=stamp, settings=settings(), source="casa_fixing")
    assert not session_allows(ticker="OTHER", timestamp=stamp, settings=settings(), source="casa_fixing")


def test_price_band_applies_to_simulated_execution():
    stock = SimpleNamespace(symbol="ATW", exchange="Casablanca", country="MA", currency="MAD")
    args = dict(stock=stock, timestamp=local("2026-12-22", 10, 0), settings=settings())
    validate_execution(**args, quote_price=Decimal("100"))
    with pytest.raises(ValueError, match="outside"):
        validate_execution(**args, quote_price=Decimal("111"))
