"""Conservative session checks for Casablanca central-book cash instruments."""

from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.config import Settings

CASABLANCA = ZoneInfo("Africa/Casablanca")
AUCTION_SOURCE = "casa_fixing"


def is_casablanca(stock) -> bool:
    exchange = (stock.exchange or "").upper().strip()
    country = (stock.country or "").upper().strip()
    return (
        "CASABLANCA" in exchange or exchange in {"CAS", "XCAS"}
        or (country in {"MA", "MOROCCO", "MAROC"} and stock.currency == "MAD")
    )


def session_allows(*, ticker: str, timestamp: datetime, settings: Settings, source: str | None = None) -> bool:
    """Require a verified date and group. Fixings require an identified auction print."""
    local = timestamp.astimezone(CASABLANCA)
    mode = settings.casa_trading_calendar.get(local.date().isoformat())
    group = settings.casa_trading_groups.get(ticker.upper())
    if local.weekday() >= 5 or mode not in {"regular", "ramadan"}:
        return False
    clock = local.time().replace(tzinfo=None)
    ramadan = mode == "ramadan"
    if group == "01":
        # Wait for the maximum random opening-fixing extension.
        if (time(10, 3) if ramadan else time(9, 33)) <= clock < (time(13, 20) if ramadan else time(15, 20)):
            return True
        fixing = time(13, 30) if ramadan else time(15, 30)
    elif group in {"03", "04", "06", "07"}:
        fixing = time(12, 30) if ramadan else time(14, 30)
    elif group == "05":
        fixing = time(13, 0) if ramadan else time(15, 0)
    else:
        return False
    start = datetime.combine(local.date(), fixing, tzinfo=CASABLANCA)
    return source == AUCTION_SOURCE and start <= local < start + timedelta(minutes=3)


def validate_execution(*, stock, timestamp: datetime, quote_price: Decimal,
                       settings: Settings, source: str | None = None) -> None:
    if not is_casablanca(stock):
        return
    if stock.currency != "MAD":
        raise ValueError("Casablanca execution requires a verified MAD quote")
    if not session_allows(ticker=stock.symbol, timestamp=timestamp, settings=settings, source=source):
        raise ValueError("Casablanca session is closed or its calendar and group are unverified")
    band = settings.casa_price_bands.get(timestamp.astimezone(CASABLANCA).date().isoformat(), {}).get(stock.symbol)
    if not band or not all(Decimal(str(value)).is_finite() for value in band):
        raise ValueError("A verified Casablanca price band is required")
    lower, upper = map(lambda value: Decimal(str(value)), band)
    if not 0 < lower <= quote_price <= upper:
        raise ValueError("Simulated execution price is outside the Casablanca price band")
