"""WebSocket helper and scheduled-research configuration tests."""

from app.api.routes.stream import _parse_bool, _parse_interval, _parse_tickers
from app.config import Settings
from app.scheduler.research import ScheduledResearchRunner


def test_market_stream_ticker_parser_normalizes_and_limits():
    assert _parse_tickers("msft, aapl, , bad symbol, SPY, msft") == [
        "MSFT",
        "AAPL",
        "SPY",
    ]
    assert _parse_tickers(None) == []
    assert _parse_tickers("") == []
    assert len(_parse_tickers(",".join(f"T{index}" for index in range(40)))) == 25


def test_stream_interval_and_boolean_parsing_are_bounded():
    assert _parse_interval(None) == 5.0
    assert _parse_interval("0.2") == 1.0
    assert _parse_interval("9999") == 300.0
    assert _parse_interval("not-a-number") == 5.0
    assert _parse_interval("7.5") == 7.5

    assert _parse_bool(None, default=False) is False
    assert _parse_bool("true", default=False) is True
    assert _parse_bool("on", default=False) is True
    assert _parse_bool("0", default=True) is False


def test_scheduled_research_is_opt_in():
    disabled = ScheduledResearchRunner(Settings(scheduled_research_enabled=False))
    assert disabled.enabled is False
    assert disabled.start() is None
    assert disabled._task is None


def test_scheduled_research_ticker_configuration_is_normalized():
    settings = Settings(
        scheduled_research_tickers=" msft, AAPL,msft, ,NVDA "
    )
    assert settings.scheduled_research_ticker_list == ["MSFT", "AAPL", "NVDA"]

    enabled = ScheduledResearchRunner(
        Settings(
            scheduled_research_enabled=True,
            scheduled_research_interval_minutes=15,
        )
    )
    assert enabled.enabled is True
