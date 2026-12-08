"""Historical Backtest Visualizer Page."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure the project root (tradeMind/) is on sys.path so that `frontend`
# package imports work no matter the working directory Streamlit runs from.
_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import pandas as pd
import streamlit as st

from frontend.components.charts import (
    create_backtest_equity_chart,
    create_backtest_price_chart,
)
from frontend.components.forms import ticker_selector
from frontend.services.cache import (
    cached_backtest,
    cached_market_data,
    cached_optimization,
    invalidate_backtests,
)

STRATEGIES = [
    "consensus",
    "moving_average_crossover",
    "rsi_mean_reversion",
    "macd_momentum",
    "trend_following",
    "bollinger_bands",
    "volume_weighted",
]


def main() -> None:
    st.title("🧪 Backtest Visualizer")
    st.caption(
        "Simulate a rule-based strategy over stored historical bars. "
        "Results are deterministic and do not represent future returns."
    )

    col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
    with col1:
        ticker = ticker_selector("Ticker Symbol", key="backtest_ticker", default="MSFT")
    with col2:
        period = st.selectbox(
            "Period", ["6mo", "1y", "2y", "5y"], index=1, key="backtest_period"
        )
    with col3:
        interval = st.selectbox(
            "Interval", ["1d", "1wk"], index=0, key="backtest_interval"
        )
    with col4:
        strategy = st.selectbox(
            "Strategy", STRATEGIES, index=0, key="backtest_strategy"
        )

    col5, col6, col7, col8 = st.columns([1, 1, 1, 1])
    with col5:
        initial_cash = st.number_input(
            "Initial cash",
            min_value=1_000.0,
            value=100_000.0,
            step=1_000.0,
            key="backtest_cash",
        )
    with col6:
        risk_per_trade = st.number_input(
            "Risk per trade",
            min_value=0.001,
            max_value=0.5,
            value=0.01,
            step=0.005,
            format="%.3f",
            key="backtest_risk",
        )
    with col7:
        max_position_pct = st.number_input(
            "Max position %",
            min_value=0.01,
            max_value=1.0,
            value=0.10,
            step=0.01,
            format="%.2f",
            key="backtest_max_position",
        )
    with col8:
        st.write("")
        run = st.button("▶️ Run Backtest", type="primary", use_container_width=True)

    if not ticker:
        st.warning("Select a ticker symbol to backtest.")
        return

    if run:
        invalidate_backtests()
        st.session_state.pop("backtest_result", None)
        st.session_state.pop("optimization_result", None)

    result = st.session_state.get("backtest_result")
    result_key = _result_key(
        ticker,
        period,
        interval,
        strategy,
        initial_cash,
        risk_per_trade,
        max_position_pct,
    )
    if run or (result and result.get("_key") != result_key):
        with st.spinner(f"Backtesting {ticker}..."):
            try:
                result = cached_backtest(
                    ticker,
                    period,
                    interval,
                    strategy,
                    initial_cash,
                    risk_per_trade,
                    max_position_pct,
                )
            except Exception as exc:
                st.error(f"Backtest failed: {exc}")
                return
        result["_key"] = result_key
        st.session_state["backtest_result"] = result

    if not result:
        st.info("Choose a strategy and run a backtest to see the equity curve.")
        return

    _render_summary(result)
    st.plotly_chart(
        create_backtest_equity_chart(result), use_container_width=True
    )

    try:
        market = cached_market_data(ticker, period, interval)
        bars = market.get("data", [])
    except Exception:
        bars = []
    st.plotly_chart(
        create_backtest_price_chart(bars, result.get("trades", [])),
        use_container_width=True,
    )

    trades = result.get("trades", [])
    with st.expander(f"📋 Trades ({len(trades)})", expanded=False):
        if trades:
            trades_df = pd.DataFrame(trades)
            trades_df["entry_time"] = pd.to_datetime(
                trades_df["entry_time"]
            ).dt.strftime("%Y-%m-%d")
            trades_df["exit_time"] = pd.to_datetime(
                trades_df["exit_time"]
            ).dt.strftime("%Y-%m-%d")
            st.dataframe(trades_df, use_container_width=True, hide_index=True)
        else:
            st.caption("The strategy produced no completed trades in this window.")

    # Parameter optimization
    st.divider()
    st.subheader("🔧 Parameter Optimization")
    opt_col1, opt_col2, opt_col3 = st.columns([1, 1, 2])
    with opt_col1:
        method = st.selectbox(
            "Method", ["moving_average", "rsi"], key="optimize_method"
        )
    with opt_col2:
        optimize = st.button("⚙️ Optimize", use_container_width=True)
    with opt_col3:
        st.caption(
            "Grid-searches deterministic parameters and ranks by total return. "
            "Beware of overfitting."
        )

    optimization = st.session_state.get("optimization_result")
    if optimize:
        with st.spinner("Grid searching parameters..."):
            try:
                optimization = cached_optimization(
                    ticker, "2y" if period in {"6mo", "1y"} else period,
                    interval, method,
                )
                st.session_state["optimization_result"] = optimization
            except Exception as exc:
                st.error(f"Optimization failed: {exc}")
                optimization = None

    if optimization:
        best = optimization.get("best")
        if best:
            st.success(
                f"Best {optimization.get('method')} parameters: "
                f"{best.get('parameters')} — total return "
                f"{float(best.get('total_return_pct', 0)):+.2f}%"
            )
        rows = optimization.get("results", [])
        if rows:
            st.dataframe(
                pd.DataFrame(rows), use_container_width=True, hide_index=True
            )
        st.caption(
            f"Evaluated {optimization.get('evaluated', 0)} combinations on "
            f"{optimization.get('ticker', ticker)}."
        )


def _result_key(
    ticker: str,
    period: str,
    interval: str,
    strategy: str,
    initial_cash: float,
    risk_per_trade: float,
    max_position_pct: float,
) -> tuple:
    return (
        ticker,
        period,
        interval,
        strategy,
        float(initial_cash),
        float(risk_per_trade),
        float(max_position_pct),
    )


def _render_summary(result: dict) -> None:
    total_return = float(result.get("total_return_pct", 0))
    benchmark = float(result.get("buy_and_hold_return_pct", 0))
    m1, m2, m3, m4 = st.columns(4)
    m1.metric(
        "Total Return",
        f"{total_return:+.2f}%",
        f"{(total_return - benchmark):+.2f}% vs buy & hold",
    )
    m2.metric("Final Equity", f"${float(result.get('final_equity', 0)):,.2f}")
    m3.metric("Max Drawdown", f"{float(result.get('max_drawdown_pct', 0)):.2f}%")
    sharpe = result.get("sharpe_ratio")
    m4.metric("Sharpe Ratio", "—" if sharpe is None else f"{float(sharpe):.2f}")

    m5, m6, m7, m8 = st.columns(4)
    m5.metric("Trades", int(result.get("total_trades", 0)))
    m6.metric("Win Rate", f"{float(result.get('win_rate_pct', 0)):.1f}%")
    profit_factor = result.get("profit_factor")
    m7.metric(
        "Profit Factor",
        "—" if profit_factor is None else f"{float(profit_factor):.2f}",
    )
    m8.metric("Exposure", f"{float(result.get('exposure_pct', 0)):.1f}%")
    st.caption(
        f"{result.get('ticker')} · {result.get('strategy')} · "
        f"{result.get('period')} ({result.get('interval')}) · "
        f"initial cash ${float(result.get('initial_cash', 0)):,.0f}"
    )


if __name__ == "__main__":
    main()
