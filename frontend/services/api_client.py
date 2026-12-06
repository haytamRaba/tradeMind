"""HTTP client for calling FastAPI backend."""

from __future__ import annotations

from typing import Any

import httpx
import streamlit as st

from frontend.config import get_frontend_settings


class APIClient:
    """Thin wrapper around httpx for backend communication."""

    def __init__(self, api_key: str | None = None):
        self.settings = get_frontend_settings()
        self.api_key = (
            api_key
            or st.session_state.get("api_key")
            or self.settings.api_key
        )
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        """Lazily create async client."""
        if self._client is None:
            headers = {}
            if self.api_key:
                headers["X-API-Key"] = self.api_key
            self._client = httpx.AsyncClient(
                base_url=self.settings.api_base_url,
                timeout=self.settings.api_timeout,
                headers=headers,
            )
        return self._client

    async def close(self):
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self):
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit - close client."""
        await self.close()

    # Market Data endpoints
    async def get_market_data(self, ticker: str, period: str = "1mo", interval: str = "1d") -> dict[str, Any]:
        """Fetch market data for a ticker."""
        resp = await self.client.get(
            f"/api/v1/market-data/{ticker}",
            params={"period": period, "interval": interval},
        )
        resp.raise_for_status()
        return resp.json()

    async def get_latest_price(self, ticker: str) -> dict[str, Any]:
        """Get latest price for a ticker."""
        resp = await self.client.get(f"/api/v1/market-data/{ticker}/latest")
        resp.raise_for_status()
        return resp.json()

    async def get_history(self, ticker: str, start: str | None = None, end: str | None = None) -> dict[str, Any]:
        """Get historical data for a ticker."""
        params = {}
        if start:
            params["start"] = start
        if end:
            params["end"] = end
        resp = await self.client.get(f"/api/v1/market-data/{ticker}/history", params=params)
        resp.raise_for_status()
        return resp.json()

    # Symbol catalog endpoints
    async def get_symbols(self, query: str | None = None, limit: int = 1000) -> dict[str, Any]:
        """Return every saved ticker symbol for the selectors."""
        params: dict[str, Any] = {"limit": limit}
        if query:
            params["q"] = query
        resp = await self.client.get("/api/v1/symbols", params=params)
        resp.raise_for_status()
        return resp.json()

    async def sync_symbols(self) -> dict[str, Any]:
        """Seed/refresh the bundled symbol catalog."""
        resp = await self.client.post("/api/v1/symbols/sync")
        resp.raise_for_status()
        return resp.json()

    # Backtesting endpoints
    async def run_backtest(
        self,
        ticker: str,
        *,
        period: str = "1y",
        interval: str = "1d",
        strategy: str = "consensus",
        initial_cash: float = 100_000,
        risk_per_trade: float = 0.01,
        max_position_pct: float = 0.10,
    ) -> dict[str, Any]:
        """Run a historical backtest for one strategy."""
        resp = await self.client.get(
            f"/api/v1/backtests/{ticker}",
            params={
                "period": period,
                "interval": interval,
                "strategy": strategy,
                "initial_cash": initial_cash,
                "risk_per_trade": risk_per_trade,
                "max_position_pct": max_position_pct,
            },
        )
        resp.raise_for_status()
        return resp.json()

    async def optimize_backtest(
        self,
        ticker: str,
        *,
        period: str = "2y",
        interval: str = "1d",
        method: str = "moving_average",
        top_n: int = 10,
    ) -> dict[str, Any]:
        """Grid-search strategy parameters on stored history."""
        resp = await self.client.get(
            f"/api/v1/backtests/{ticker}/optimize",
            params={
                "period": period,
                "interval": interval,
                "method": method,
                "top_n": top_n,
            },
        )
        resp.raise_for_status()
        return resp.json()

    # Research Agent endpoints
    async def run_research(self, ticker: str, period: str = "6mo", interval: str = "1d") -> dict[str, Any]:
        """Run research agent analysis."""
        resp = await self.client.post(
            "/api/v1/agents/research/{ticker}".format(ticker=ticker),
            params={"period": period, "interval": interval},
        )
        resp.raise_for_status()
        return resp.json()

    async def run_rationale(self, ticker: str, period: str = "6mo", interval: str = "1d") -> dict[str, Any]:
        """Return structured rationale for the research signal."""
        resp = await self.client.get(
            f"/api/v1/agents/rationale/{ticker}",
            params={"period": period, "interval": interval},
        )
        resp.raise_for_status()
        return resp.json()

    async def run_debate(self, ticker: str, period: str = "6mo", interval: str = "1d") -> dict[str, Any]:
        """Run the bull/bear/risk debate."""
        resp = await self.client.get(
            f"/api/v1/agents/debate/{ticker}",
            params={"period": period, "interval": interval},
        )
        resp.raise_for_status()
        return resp.json()

    async def score_news(self, ticker: str, headlines: list[str] | None = None) -> dict[str, Any]:
        """Score supplied headlines (or fetch Yahoo headlines when omitted)."""
        resp = await self.client.post(
            "/api/v1/agents/news/sentiment",
            json={"ticker": ticker, "headlines": headlines or []},
        )
        resp.raise_for_status()
        return resp.json()

    async def get_fundamentals(self, ticker: str) -> dict[str, Any]:
        """Run the fundamental checklist for a ticker."""
        resp = await self.client.get(f"/api/v1/agents/fundamentals/{ticker}")
        resp.raise_for_status()
        return resp.json()

    async def deep_research(
        self,
        ticker: str,
        *,
        period: str = "6mo",
        interval: str = "1d",
        include_news: bool = False,
        include_fundamentals: bool = False,
    ) -> dict[str, Any]:
        """Combine report, rationale, debate, and optional extra sections."""
        resp = await self.client.get(
            f"/api/v1/agents/deep-research/{ticker}",
            params={
                "period": period,
                "interval": interval,
                "include_news": include_news,
                "include_fundamentals": include_fundamentals,
            },
        )
        resp.raise_for_status()
        return resp.json()

    # Trading Agent endpoints
    async def execute_trade(
        self, ticker: str, idempotency_key: str, portfolio: str = "default"
    ) -> dict[str, Any]:
        """Execute paper trade based on research."""
        resp = await self.client.post(
            f"/api/v1/agents/trading/{ticker}/execute",
            params={"portfolio": portfolio},
            json={"idempotency_key": idempotency_key},
        )
        resp.raise_for_status()
        return resp.json()

    # Paper Trading endpoints
    async def get_portfolio(self, portfolio: str = "default") -> dict[str, Any]:
        """Get paper trading portfolio."""
        resp = await self.client.get(
            "/api/v1/paper-trading/portfolio",
            params={"portfolio": portfolio},
        )
        resp.raise_for_status()
        return resp.json()

    async def get_orders(self, limit: int = 100, portfolio: str = "default") -> list[dict[str, Any]]:
        """Get paper trading order history."""
        resp = await self.client.get(
            "/api/v1/paper-trading/orders",
            params={"limit": limit, "portfolio": portfolio},
        )
        resp.raise_for_status()
        return resp.json()

    async def monitor_positions(self, portfolio: str = "default") -> dict[str, Any]:
        """Monitor and trigger protective stops."""
        resp = await self.client.post(
            "/api/v1/paper-trading/monitor",
            params={"portfolio": portfolio},
        )
        resp.raise_for_status()
        return resp.json()

    # Portfolio management endpoints
    async def list_portfolios(self) -> list[dict[str, Any]]:
        resp = await self.client.get("/api/v1/portfolios")
        resp.raise_for_status()
        return resp.json()

    async def create_portfolio(self, name: str, starting_cash: float | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"name": name}
        if starting_cash is not None:
            payload["starting_cash"] = starting_cash
        resp = await self.client.post("/api/v1/portfolios", json=payload)
        resp.raise_for_status()
        return resp.json()

    async def get_correlations(self, portfolio: str, tickers: list[str] | None = None) -> dict[str, Any]:
        params = {"tickers": ",".join(tickers)} if tickers else {}
        resp = await self.client.get(
            f"/api/v1/portfolios/{portfolio}/correlations", params=params
        )
        resp.raise_for_status()
        return resp.json()

    async def get_risk_parity(self, portfolio: str, tickers: list[str] | None = None) -> dict[str, Any]:
        params = {"tickers": ",".join(tickers)} if tickers else {}
        resp = await self.client.get(
            f"/api/v1/portfolios/{portfolio}/risk-parity", params=params
        )
        resp.raise_for_status()
        return resp.json()

    async def rebalance(
        self,
        portfolio: str,
        *,
        tickers: list[str],
        method: str = "equal",
        execute: bool = False,
    ) -> dict[str, Any]:
        resp = await self.client.post(
            f"/api/v1/portfolios/{portfolio}/rebalance",
            json={"tickers": tickers, "method": method, "execute": execute},
        )
        resp.raise_for_status()
        return resp.json()

    # Alerts
    async def get_alerts(self, limit: int = 100, acknowledged: bool | None = None) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": limit}
        if acknowledged is not None:
            params["acknowledged"] = acknowledged
        resp = await self.client.get("/api/v1/alerts", params=params)
        resp.raise_for_status()
        return resp.json()

    async def acknowledge_alert(self, alert_id: int) -> dict[str, Any]:
        resp = await self.client.post(f"/api/v1/alerts/{alert_id}/acknowledge")
        resp.raise_for_status()
        return resp.json()

    # Health check
    async def health_check(self) -> dict[str, Any]:
        """Check API health."""
        resp = await self.client.get("/health")
        return resp.json()


# Singleton instance for session
@st.cache_resource
def get_api_client(api_key: str | None = None) -> APIClient:
    """Get cached API client instance."""
    return APIClient(api_key)


# Helper function for easy one-shot calls
async def _run_with_client(api_key: str | None, coro_factory):
    """Run a coroutine with a fresh client and close it."""
    client = APIClient(api_key)
    try:
        return await coro_factory(client)
    finally:
        await client.close()