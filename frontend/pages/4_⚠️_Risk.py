"""Risk Monitor Page."""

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
    cached_portfolio,
    cached_portfolios,
    cached_symbols,
    invalidate_alerts,
    invalidate_portfolio,
)


def main():
    st.title("⚠️ Risk Monitor")

    try:
        portfolios = cached_portfolios()
    except Exception:
        portfolios = []
    portfolio_names = [item.get("name", "default") for item in portfolios] or ["default"]
    if "default" not in portfolio_names:
        portfolio_names.insert(0, "default")
    portfolio_name = st.selectbox(
        "Paper Portfolio", portfolio_names, key="risk_portfolio"
    )

    # Refresh
    if st.button("🔄 Refresh Risk Data", use_container_width=True):
        invalidate_portfolio()
        invalidate_alerts()
        st.rerun()

    # Load portfolio
    with st.spinner("Loading risk data..."):
        try:
            portfolio = cached_portfolio(portfolio_name)
        except Exception as e:
            st.error(f"Failed to load data: {e}")
            return

    # Risk limits (from settings)
    st.subheader("📏 Risk Limits")
    limits = {
        "Max Risk per Trade": "1.00%",
        "Max Position Size": "10.00%",
        "Max Portfolio Exposure": "50.00%",
        "Max Daily Loss": "5.00%",
        "Max Open Positions": "10",
        "Max Pairwise Correlation": "85.00%",
    }

    col1, col2 = st.columns(2)
    for i, (name, value) in enumerate(limits.items()):
        with col1 if i % 2 == 0 else col2:
            st.metric(name, value)

    # Current risk metrics
    st.divider()
    st.subheader("📊 Current Risk Metrics")

    equity = portfolio.get("equity", 0)
    cash = portfolio.get("cash", 0)
    exposure = portfolio.get("market_exposure", 0)
    positions = portfolio.get("positions", [])
    realized_today = portfolio.get("realized_pnl_today", 0)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Portfolio Exposure", f"{exposure/equity*100:.2f}%" if equity > 0 else "0%", delta=f"Limit: 50%")
    m2.metric("Open Positions", len(positions), delta=f"Limit: 10")
    m3.metric("Daily P&L", f"${realized_today:,.2f}", delta=f"Limit: -${equity*0.05:,.2f}")
    m4.metric("Available Cash", f"${cash:,.2f}", delta=f"{(cash/equity)*100:.1f}% of equity" if equity > 0 else "N/A")

    # Exposure bar
    st.progress(min(exposure / (equity * 0.5), 1.0) if equity > 0 else 0, text=f"Portfolio Exposure: {exposure/equity*100:.1f}% / 50%")

    # Position sizing calculator
    st.divider()
    st.subheader("🧮 Position Size Calculator")

    with st.form("position_sizer"):
        col1, col2, col3 = st.columns(3)
        with col1:
            entry_price = st.number_input("Entry Price ($)", min_value=0.01, value=100.0, step=0.01)
            stop_loss = st.number_input("Stop Loss ($)", min_value=0.01, value=95.0, step=0.01)
        with col2:
            risk_pct = st.number_input("Risk per Trade (%)", min_value=0.1, max_value=10.0, value=1.0, step=0.1)
            max_pos_pct = st.number_input("Max Position (%)", min_value=1.0, max_value=50.0, value=10.0, step=1.0)
        with col3:
            max_port_pct = st.number_input("Max Portfolio (%)", min_value=10.0, max_value=100.0, value=50.0, step=5.0)
            current_positions = st.number_input("Current Positions", min_value=0, max_value=20, value=len(positions))

        submitted = st.form_submit_button("Calculate Size", type="primary")

        if submitted:
            if stop_loss >= entry_price:
                st.error("Stop loss must be below entry price for BUY orders")
            else:
                calculate_position_size(
                    equity=equity,
                    cash=cash,
                    entry_price=entry_price,
                    stop_loss=stop_loss,
                    risk_pct=risk_pct / 100,
                    max_pos_pct=max_pos_pct / 100,
                    max_port_pct=max_port_pct / 100,
                    current_positions=current_positions,
                    current_exposure=exposure,
                )

    # Position risk breakdown
    if positions:
        st.divider()
        st.subheader("📦 Position Risk Breakdown")

        for pos in positions:
            with st.expander(f"{pos['ticker']} - {pos['quantity']} shares"):
                entry = pos["average_entry_price"]
                current = pos["latest_price"]
                stop = pos["stop_loss"]
                target = pos["take_profit"]
                qty = pos["quantity"]

                unrealized = (current - entry) * qty
                unrealized_pct = (current - entry) / entry * 100
                risk_per_share = entry - stop
                total_risk = risk_per_share * qty
                risk_pct_of_equity = total_risk / equity * 100 if equity > 0 else 0

                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Entry", f"${entry:.2f}")
                c2.metric("Current", f"${current:.2f}", f"{unrealized_pct:+.2f}%")
                c3.metric("Stop Loss", f"${stop:.2f}", f"Risk/share: ${risk_per_share:.2f}")
                c4.metric("Take Profit", f"${target:.2f}" if target else "N/A")

                c5, c6, c7 = st.columns(3)
                c5.metric("Position Value", f"${pos['market_value']:,.2f}")
                c6.metric("Total Risk", f"${total_risk:,.2f}", f"{risk_pct_of_equity:.2f}% of equity")
                c7.metric("Unrealized P&L", f"${unrealized:,.2f}")

    # Portfolio construction and rebalancing
    st.divider()
    st.subheader("🧮 Portfolio Construction")
    try:
        symbol_options = [item["symbol"] for item in cached_symbols()]
    except Exception:
        symbol_options = []
    position_tickers = [position["ticker"] for position in positions]
    default_universe = position_tickers or [
        symbol for symbol in ["MSFT", "AAPL", "NVDA", "SPY"] if symbol in symbol_options
    ]
    universe = st.multiselect(
        "Universe",
        options=sorted(set(symbol_options + position_tickers)),
        default=default_universe,
        key="risk_universe",
    )
    allocation_col, correlation_col, preview_col, execute_col = st.columns(4)
    with allocation_col:
        if st.button("Risk parity weights", use_container_width=True):
            if len(universe) < 1:
                st.warning("Select at least one ticker.")
            else:
                try:
                    result = run_async(
                        lambda client: client.get_risk_parity(
                            portfolio_name, universe
                        )
                    )
                    st.session_state["risk_parity_weights"] = result.get(
                        "weights", {}
                    )
                except Exception as exc:
                    st.error(f"Risk parity failed: {exc}")
    with correlation_col:
        if st.button("Correlation matrix", use_container_width=True):
            if len(universe) < 2:
                st.warning("Select at least two tickers.")
            else:
                try:
                    result = run_async(
                        lambda client: client.get_correlations(
                            portfolio_name, universe
                        )
                    )
                    st.session_state["risk_correlations"] = result.get("matrix", {})
                except Exception as exc:
                    st.error(f"Correlation failed: {exc}")
    with preview_col:
        if st.button("Preview rebalance", use_container_width=True):
            if not universe:
                st.warning("Select at least one ticker.")
            else:
                try:
                    st.session_state["rebalance_preview"] = run_async(
                        lambda client: client.rebalance(
                            portfolio_name, tickers=universe, method="risk_parity"
                        )
                    )
                except Exception as exc:
                    st.error(f"Rebalance preview failed: {exc}")
    with execute_col:
        execute_rebalance = st.checkbox(
            "Execute orders", key="risk_execute_rebalance"
        )
        if st.button("Rebalance now", use_container_width=True):
            if not universe:
                st.warning("Select at least one ticker.")
            else:
                try:
                    result = run_async(
                        lambda client: client.rebalance(
                            portfolio_name,
                            tickers=universe,
                            method="risk_parity",
                            execute=execute_rebalance,
                        )
                    )
                    st.session_state["rebalance_preview"] = result
                    invalidate_portfolio()
                    st.success(
                        f"Rebalance plan: {len(result.get('plan', []))} orders, "
                        f"{len(result.get('executed', []))} executed."
                    )
                except Exception as exc:
                    st.error(f"Rebalance failed: {exc}")

    if st.session_state.get("risk_parity_weights"):
        st.markdown("**Risk-parity target weights**")
        weights = st.session_state["risk_parity_weights"]
        st.dataframe(
            [
                {"ticker": ticker, "weight": f"{weight:.2%}"}
                for ticker, weight in sorted(weights.items())
            ],
            use_container_width=True,
            hide_index=True,
        )
    if st.session_state.get("risk_correlations"):
        st.markdown("**Return correlation matrix**")
        matrix = st.session_state["risk_correlations"]
        st.dataframe(pd.DataFrame(matrix).T, use_container_width=True)
    if st.session_state.get("rebalance_preview"):
        preview = st.session_state["rebalance_preview"]
        st.markdown("**Rebalance plan**")
        st.dataframe(
            pd.DataFrame(preview.get("plan", [])),
            use_container_width=True,
            hide_index=True,
        )
        if preview.get("executed"):
            st.markdown("**Executed orders**")
            st.dataframe(
                pd.DataFrame(preview["executed"]),
                use_container_width=True,
                hide_index=True,
            )

    # Alert history
    st.divider()
    st.subheader("🔔 Alerts")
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
            f"{alert.get('message')} `{alert.get('ticker') or ''}` "
            f"— {alert.get('created_at', '')}"
        )
        if not alert.get("acknowledged"):
            if cols[2].button("Ack", key=f"risk_ack_{alert.get('id')}"):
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


def calculate_position_size(
    equity: float,
    cash: float,
    entry_price: float,
    stop_loss: float,
    risk_pct: float,
    max_pos_pct: float,
    max_port_pct: float,
    current_positions: int,
    current_exposure: float,
):
    """Calculate position size based on risk parameters."""
    from decimal import Decimal, ROUND_FLOOR

    equity_d = Decimal(str(equity))
    cash_d = Decimal(str(cash))
    entry_d = Decimal(str(entry_price))
    stop_d = Decimal(str(stop_loss))
    risk_pct_d = Decimal(str(risk_pct))
    max_pos_pct_d = Decimal(str(max_pos_pct))
    max_port_pct_d = Decimal(str(max_port_pct))
    exposure_d = Decimal(str(current_exposure))

    if entry_d <= 0 or stop_d <= 0 or stop_d >= entry_d:
        st.error("Invalid prices: stop loss must be positive and below entry")
        return

    risk_per_share = entry_d - stop_d
    risk_budget = equity_d * risk_pct_d
    position_capacity = max(Decimal("0"), equity_d * max_pos_pct_d - Decimal("0"))
    portfolio_capacity = max(Decimal("0"), equity_d * max_port_pct_d - exposure_d)
    maximum_value = min(
        risk_budget / risk_per_share * entry_d,
        position_capacity,
        portfolio_capacity,
        cash_d,
    )
    shares = (maximum_value / entry_d).to_integral_value(rounding=ROUND_FLOOR)
    shares = max(Decimal("0"), shares)

    # Results
    st.success("✅ Calculation Complete")
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Shares", int(shares))
    r2.metric("Position Value", f"${float(shares * entry_d):,.2f}")
    r3.metric("Risk Amount", f"${float(shares * risk_per_share):,.2f}")
    r4.metric("Cash After", f"${float(cash_d - shares * entry_d):,.2f}")

    # Warnings
    if shares == 0:
        st.warning("⚠️ Position size is 0 - check risk limits or available cash")
    if current_positions >= 10:
        st.warning("⚠️ Maximum open positions (10) reached")
    if current_exposure / equity > max_port_pct if equity > 0 else False:
        st.warning("⚠️ Portfolio exposure limit reached")


if __name__ == "__main__":
    main()