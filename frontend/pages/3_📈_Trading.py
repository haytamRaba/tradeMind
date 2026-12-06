"""Paper Trading Dashboard Page."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure the project root (tradeMind/) is on sys.path so that `frontend`
# package imports work no matter the working directory Streamlit runs from.
_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import streamlit as st
import pandas as pd

from frontend.services.api_client import get_api_client
from frontend.services.async_runner import run_async
from frontend.services.cache import (
    cached_alerts,
    cached_orders,
    cached_portfolio,
    cached_portfolios,
    invalidate_alerts,
    invalidate_orders,
    invalidate_portfolio,
)
from frontend.components.charts import create_equity_curve, create_pnl_chart
from frontend.components.forms import ticker_selector
from frontend.components.live_feed import render_live_position_feed


def main():
    st.title("📈 Paper Trading Dashboard")

    # Portfolio selection and creation
    try:
        portfolios = cached_portfolios()
    except Exception:
        portfolios = []
    portfolio_names = [item.get("name", "default") for item in portfolios] or ["default"]
    if "default" not in portfolio_names:
        portfolio_names.insert(0, "default")
    portfolio_col, refresh_col, monitor_col, create_col = st.columns([2, 1, 1, 1])
    with portfolio_col:
        portfolio = st.selectbox(
            "Paper Portfolio", portfolio_names, key="trading_portfolio"
        )
    with refresh_col:
        if st.button("🔄 Refresh", use_container_width=True):
            invalidate_portfolio()
            invalidate_orders()
            invalidate_alerts()
            st.rerun()
    with monitor_col:
        if st.button("🔍 Monitor Stops", use_container_width=True):
            monitor_positions(portfolio)
    with create_col:
        with st.popover("➕ New Portfolio"):
            new_name = st.text_input("Name", key="new_portfolio_name")
            new_cash = st.number_input(
                "Starting cash",
                min_value=1_000.0,
                value=100_000.0,
                step=1_000.0,
                key="new_portfolio_cash",
            )
            if st.button("Create", type="primary", key="create_portfolio_btn"):
                if new_name.strip():
                    try:
                        run_async(
                            lambda client: client.create_portfolio(
                                new_name.strip(), new_cash
                            )
                        )
                        invalidate_portfolio()
                        invalidate_orders()
                        st.success(f"Created portfolio '{new_name.strip().lower()}'")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not create portfolio: {exc}")
                else:
                    st.warning("Enter a portfolio name.")

    # Load portfolio
    with st.spinner("Loading portfolio..."):
        try:
            portfolio_data = cached_portfolio(portfolio)
            orders = cached_orders(50, portfolio)
        except Exception as e:
            st.error(f"Failed to load data: {e}")
            return

    # Portfolio overview
    st.subheader("💼 Portfolio Overview")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Equity", f"${portfolio_data.get('equity', 0):,.2f}")
    m2.metric("Cash", f"${portfolio_data.get('cash', 0):,.2f}")
    m3.metric("Market Exposure", f"${portfolio_data.get('market_exposure', 0):,.2f}")
    m4.metric("Unrealized P&L", f"${portfolio_data.get('unrealized_pnl', 0):,.2f}")

    m5, m6, m7 = st.columns(3)
    m5.metric("Realized P&L (Today)", f"${portfolio_data.get('realized_pnl_today', 0):,.2f}")
    m6.metric("Starting Cash", f"${portfolio_data.get('starting_cash', 0):,.2f}")
    m7.metric("Positions", len(portfolio_data.get('positions', [])))

    # Positions table
    positions = portfolio_data.get("positions", [])
    if positions:
        st.subheader("📦 Open Positions")
        pos_df = pd.DataFrame(positions)
        pos_df["unrealized_pnl_pct"] = ((pos_df["latest_price"] - pos_df["average_entry_price"]) / pos_df["average_entry_price"] * 100).round(2)
        pos_df["market_value"] = pos_df["market_value"].round(2)
        pos_df["unrealized_pnl"] = pos_df["unrealized_pnl"].round(2)

        # Format for display
        display_cols = ["ticker", "quantity", "average_entry_price", "latest_price", "market_value", "unrealized_pnl", "unrealized_pnl_pct", "stop_loss", "take_profit"]
        st.dataframe(
            pos_df[display_cols].style.format({
                "average_entry_price": "${:.2f}",
                "latest_price": "${:.2f}",
                "market_value": "${:,.2f}",
                "unrealized_pnl": "${:,.2f}",
                "unrealized_pnl_pct": "{:+.2f}%",
                "stop_loss": "${:.2f}",
                "take_profit": "${:.2f}",
            }).map(lambda v: "color: green" if isinstance(v, (int, float)) and v > 0 else ("color: red" if isinstance(v, (int, float)) and v < 0 else ""), subset=["unrealized_pnl", "unrealized_pnl_pct"]),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No open positions")

    # Live WebSocket position monitoring
    with st.expander("🔴 Live Position Feed (WebSocket)", expanded=False):
        monitor_live = st.toggle(
            "Monitor protective stops on every tick",
            value=False,
            key="live_monitor_stops",
        )
        render_live_position_feed(
            portfolio,
            interval_seconds=10,
            monitor=monitor_live,
            height=280,
        )

    # Execute trade section
    st.divider()
    st.subheader("🎯 Execute Trade")
    with st.form("execute_trade"):
        col1, col2, col3 = st.columns(3)
        with col1:
            trade_ticker = ticker_selector(
                "Ticker", key="trade_ticker", default="MSFT"
            )
        with col2:
            idempotency_key = st.text_input("Idempotency Key", placeholder="trade-msft-20240115")
        with col3:
            st.write("")  # spacer
            submit = st.form_submit_button("Execute Trade", type="primary", use_container_width=True)

        if submit and trade_ticker and idempotency_key:
            execute_trade(trade_ticker, idempotency_key, portfolio)

    # Order history
    st.divider()
    st.subheader("📜 Order History")
    if orders:
        orders_df = pd.DataFrame(orders)
        orders_df["created_at"] = pd.to_datetime(orders_df["created_at"]).dt.strftime("%Y-%m-%d %H:%M:%S")
        st.dataframe(
            orders_df[["order_id", "ticker", "side", "status", "quantity", "execution_price", "stop_loss", "take_profit", "realized_pnl", "created_at"]],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No orders yet")

    # Alerts
    with st.expander("🔔 Recent Alerts", expanded=False):
        try:
            alerts = cached_alerts(50)
        except Exception as exc:
            alerts = []
            st.caption(f"Alerts unavailable: {exc}")
        if not alerts:
            st.caption("No alerts yet.")
        for alert in alerts:
            cols = st.columns([1, 4, 1])
            cols[0].write(f"**{alert.get('severity')}**")
            cols[1].write(
                f"{alert.get('message')} "
                f"`{alert.get('ticker') or ''}` — {alert.get('created_at', '')}"
            )
            if not alert.get("acknowledged"):
                if cols[2].button("Ack", key=f"ack_{alert.get('id')}"):
                    try:
                        run_async(
                            lambda client, alert_id=alert["id"]: client.acknowledge_alert(
                                alert_id
                            )
                        )
                        invalidate_alerts()
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Acknowledge failed: {exc}")
            else:
                cols[2].caption("Acked")


def execute_trade(ticker: str, idempotency_key: str, portfolio: str = "default"):
    """Execute a paper trade."""
    try:
        with st.spinner(f"Executing trade for {ticker}..."):
            result = run_async(
                lambda client: client.execute_trade(
                    ticker, idempotency_key, portfolio
                )
            )
        st.success(f"Trade executed: {result.get('execution', {}).get('status', 'Unknown')}")
        st.json(result)
        invalidate_portfolio()
        invalidate_orders()
        invalidate_alerts()
        st.rerun()
    except Exception as e:
        st.error(f"Trade failed: {e}")


def monitor_positions(portfolio: str = "default"):
    """Monitor protective stops."""
    try:
        with st.spinner("Monitoring positions..."):
            result = run_async(
                lambda client: client.monitor_positions(portfolio)
            )
        st.success(f"Monitoring complete: {len(result.get('exits', []))} exits triggered")
        if result.get("exits"):
            for exit in result["exits"]:
                st.info(f"Exit: {exit.get('ticker')} - {exit.get('message')}")
        invalidate_portfolio()
        invalidate_orders()
        invalidate_alerts()
        st.rerun()
    except Exception as e:
        st.error(f"Monitor failed: {e}")


if __name__ == "__main__":
    main()