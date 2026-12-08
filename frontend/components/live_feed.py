"""WebSocket-powered live price and position widgets for Streamlit.

Streamlit cannot hold a WebSocket in its own Python process between reruns, so
these widgets render a small HTML/JS component.  The browser connects directly
to the FastAPI WebSocket endpoint and reconnects automatically after errors.
"""

from __future__ import annotations

import json
from urllib.parse import urlencode, urlparse, urlunparse

import streamlit as st
import streamlit.components.v1 as components

from frontend.config import get_frontend_settings


def _websocket_url(path: str, params: dict[str, str]) -> str:
    settings = get_frontend_settings()
    base = st.session_state.get("api_base_url") or settings.api_base_url
    parsed = urlparse(base)
    scheme = "wss" if parsed.scheme == "https" else "ws"
    api_key = st.session_state.get("api_key") or settings.api_key
    if api_key:
        params = {**params, "api_key": api_key}
    query = urlencode(params)
    return urlunparse((scheme, parsed.netloc, path, "", query, ""))


def _market_html(tickers: list[str], interval_seconds: int) -> str:
    ws_url = _websocket_url(
        "/api/v1/ws/market-data",
        {
            "tickers": ",".join(tickers),
            "interval_seconds": str(interval_seconds),
        },
    )
    return _template(
        ws_url=ws_url,
        body="""
        <div class="status" id="status">Connecting…</div>
        <table>
          <thead><tr><th>Ticker</th><th>Close</th><th>Open</th><th>High</th><th>Low</th><th>Volume</th><th>Timestamp</th></tr></thead>
          <tbody id="rows"><tr><td colspan="7" class="empty">Waiting for data…</td></tr></tbody>
        </table>
        """,
        script="""
        function render(payload) {
          const rows = document.getElementById('rows');
          if (payload.type === 'error') {
            document.getElementById('status').textContent = payload.message || 'Stream error';
            return;
          }
          if (!payload.bars || !payload.bars.length) return;
          rows.innerHTML = payload.bars.map(bar => {
            if (bar.error) {
              return `<tr><td><b>${bar.ticker}</b></td><td colspan="6" class="error">${bar.error}</td></tr>`;
            }
            const fmt = value => Number(value).toLocaleString(undefined, {maximumFractionDigits: 4});
            return `<tr>
              <td><b>${bar.ticker}</b></td>
              <td>${fmt(bar.close)}</td>
              <td>${fmt(bar.open)}</td>
              <td>${fmt(bar.high)}</td>
              <td>${fmt(bar.low)}</td>
              <td>${Number(bar.volume).toLocaleString()}</td>
              <td>${bar.timestamp ? new Date(bar.timestamp).toLocaleString() : '-'}</td>
            </tr>`;
          }).join('');
          document.getElementById('status').textContent = 'Live — updated ' + new Date(payload.sent_at).toLocaleTimeString();
        }
        """,
    )


def _positions_html(portfolio: str, interval_seconds: int, monitor: bool) -> str:
    ws_url = _websocket_url(
        "/api/v1/ws/positions",
        {
            "portfolio": portfolio,
            "interval_seconds": str(interval_seconds),
            "monitor": "true" if monitor else "false",
        },
    )
    return _template(
        ws_url=ws_url,
        body="""
        <div class="status" id="status">Connecting…</div>
        <div class="metrics" id="metrics"></div>
        <table>
          <thead><tr><th>Ticker</th><th>Qty</th><th>Entry</th><th>Latest</th><th>Value</th><th>Unrealized</th><th>Stop</th></tr></thead>
          <tbody id="rows"><tr><td colspan="7" class="empty">Waiting for positions…</td></tr></tbody>
        </table>
        """,
        script="""
        function render(payload) {
          if (payload.type === 'error') {
            document.getElementById('status').textContent = payload.message || 'Stream error';
            return;
          }
          const snapshot = payload.portfolio || {};
          const money = value => '$' + Number(value || 0).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2});
          document.getElementById('metrics').innerHTML =
            `<span>Equity <b>${money(snapshot.equity)}</b></span>` +
            `<span>Cash <b>${money(snapshot.cash)}</b></span>` +
            `<span>Exposure <b>${money(snapshot.market_exposure)}</b></span>` +
            `<span>Unrealized <b>${money(snapshot.unrealized_pnl)}</b></span>`;
          const positions = snapshot.positions || [];
          const rows = document.getElementById('rows');
          rows.innerHTML = positions.length ? positions.map(p => `<tr>
              <td><b>${p.ticker}</b></td>
              <td>${Number(p.quantity).toLocaleString()}</td>
              <td>${money(p.average_entry_price)}</td>
              <td>${money(p.latest_price)}</td>
              <td>${money(p.market_value)}</td>
              <td class="${Number(p.unrealized_pnl) >= 0 ? 'gain' : 'loss'}">${money(p.unrealized_pnl)}</td>
              <td>${money(p.stop_loss)}</td>
            </tr>`).join('') : '<tr><td colspan="7" class="empty">No open positions</td></tr>';
          let text = 'Live — updated ' + new Date(payload.sent_at).toLocaleTimeString();
          if (payload.exits && payload.exits.length) text += ' — ' + payload.exits.map(e => e.ticker + ': ' + (e.message || 'exit')).join('; ');
          document.getElementById('status').textContent = text;
        }
        """,
    )


def _template(*, ws_url: str, body: str, script: str) -> str:
    return f"""
    <style>
      * {{ box-sizing: border-box; }}
      body {{ font-family: 'Source Sans Pro', sans-serif; margin: 0; color: #1f2937; background: transparent; }}
      .status {{ font-size: 12px; color: #6b7280; margin-bottom: 8px; }}
      .metrics {{ display: flex; gap: 18px; flex-wrap: wrap; font-size: 13px; margin-bottom: 10px; }}
      .metrics b {{ color: #111827; }}
      table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
      th {{ text-align: left; color: #6b7280; font-weight: 600; border-bottom: 1px solid #e5e7eb; padding: 5px 6px; }}
      td {{ padding: 5px 6px; border-bottom: 1px solid #f3f4f6; }}
      .gain {{ color: #047857; }} .loss {{ color: #b91c1c; }}
      .error {{ color: #b91c1c; }} .empty {{ color: #9ca3af; }}
    </style>
    {body}
    <script>
      const WS_URL = {json.dumps(ws_url)};
      let socket;
      {script}
      function connect() {{
        socket = new WebSocket(WS_URL);
        socket.onopen = () => {{ document.getElementById('status').textContent = 'Connected — waiting for the first tick…'; }};
        socket.onmessage = event => {{
          try {{ render(JSON.parse(event.data)); }} catch (err) {{ console.error(err); }}
        }};
        socket.onerror = () => {{ document.getElementById('status').textContent = 'WebSocket error — retrying…'; }};
        socket.onclose = () => {{
          document.getElementById('status').textContent = 'Disconnected — reconnecting…';
          setTimeout(connect, 3000);
        }};
      }}
      connect();
    </script>
    """


def render_live_market_feed(
    tickers: list[str], *, interval_seconds: int = 5, height: int = 230
) -> None:
    """Render a browser-side WebSocket market-data table."""
    clean = [ticker.strip().upper() for ticker in tickers if ticker.strip()]
    if not clean:
        st.info("Select at least one ticker to watch.")
        return
    components.html(
        _market_html(clean[:25], max(1, min(300, int(interval_seconds)))),
        height=height,
        scrolling=True,
    )


def render_live_position_feed(
    portfolio: str = "default",
    *,
    interval_seconds: int = 10,
    monitor: bool = False,
    height: int = 260,
) -> None:
    """Render a browser-side WebSocket position monitor."""
    components.html(
        _positions_html(
            portfolio,
            max(1, min(300, int(interval_seconds))),
            monitor,
        ),
        height=height,
        scrolling=True,
    )
