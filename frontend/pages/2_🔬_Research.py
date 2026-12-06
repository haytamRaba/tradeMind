"""Research Agent Page."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure the project root (tradeMind/) is on sys.path so that `frontend`
# package imports work no matter the working directory Streamlit runs from.
_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import streamlit as st
import json

from frontend.services.api_client import get_api_client
from frontend.services.async_runner import run_async
from frontend.services.cache import cached_research, invalidate_research
from frontend.components.forms import ticker_selector


def main():
    st.title("🔬 Research Agent")

    # Input controls
    col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
    with col1:
        ticker = ticker_selector("Ticker Symbol", key="research_ticker", default="MSFT")
    with col2:
        period = st.selectbox("Period", ["1mo", "3mo", "6mo", "1y", "2y"], index=2)
    with col3:
        interval = st.selectbox("Interval", ["1d", "1wk", "1mo"], index=0)
    with col4:
        if st.button("🔍 Analyze", type="primary", use_container_width=True):
            invalidate_research()
            st.rerun()

    if not ticker:
        st.warning("Select a ticker symbol to run research.")
        return

    # Run research
    with st.spinner(f"Running research for {ticker}..."):
        try:
            report = cached_research(ticker, period, interval)
        except Exception as e:
            st.error(f"Research failed: {e}")
            return

    # Display report
    display_research_report(report)
    display_insight_tabs(ticker, period, interval)


def display_research_report(report: dict):
    """Display the research report in a structured format."""

    # Signal badge
    signal = report.get("signal", "UNKNOWN")
    signal_colors = {"BUY": "🟢", "SELL": "🔴", "HOLD": "🟡", "INSUFFICIENT_DATA": "⚪"}
    st.markdown(f"## {signal_colors.get(signal, '⚪')} Signal: **{signal}**")

    # Key metrics
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Ticker", report.get("ticker", "N/A"))
    m2.metric("Latest Price", f"${report.get('latest_price', 0):.2f}")
    m3.metric("Stop Loss", f"${report.get('proposed_stop_loss', 0):.2f}" if report.get("proposed_stop_loss") else "N/A")
    m4.metric("Take Profit", f"${report.get('proposed_take_profit', 0):.2f}" if report.get("proposed_take_profit") else "N/A")

    # Interpretation
    if report.get("interpretation"):
        st.subheader("📝 Analysis")
        st.info(report["interpretation"])
        st.caption(f"Source: {report.get('interpretation_source', 'unknown')}")

    # Strategy breakdown
    decision = report.get("decision", {})
    strategies = decision.get("strategies", [])

    if strategies:
        st.subheader("📊 Strategy Votes")
        st.markdown(f"""
        **Consensus**: {decision.get('buy_votes', 0)} BUY | {decision.get('sell_votes', 0)} SELL | {decision.get('hold_votes', 0)} HOLD
        """)

        for strat in strategies:
            with st.expander(f"{strat.get('strategy', 'Unknown')} → **{strat.get('signal', 'UNKNOWN')}**"):
                evidence = strat.get("evidence", [])
                if evidence:
                    for ev in evidence:
                        st.write(f"• {ev}")
                else:
                    st.write("No evidence provided")

    # Limitations
    limitations = report.get("limitations", [])
    if limitations:
        st.subheader("⚠️ Limitations")
        for lim in limitations:
            st.warning(lim)

    # Data issues
    issues = report.get("data_issues", [])
    if issues:
        st.subheader("🔧 Data Issues")
        for issue in issues:
            st.error(f"{issue.get('type', 'Unknown')}: {issue.get('message', 'No message')}")

    # Raw JSON
    with st.expander("🔧 Raw Report (JSON)"):
        st.json(report)


def _cached_result(key: str) -> dict | None:
    value = st.session_state.get(key)
    return value if isinstance(value, dict) else None


def display_insight_tabs(ticker: str, period: str, interval: str) -> None:
    """Show rationale, debate, news, and fundamentals for the selected ticker."""
    st.divider()
    st.subheader("🧠 Agent Insights")
    rationale_tab, debate_tab, news_tab, fundamentals_tab = st.tabs(
        ["Trade Rationale", "Multi-Agent Debate", "News Sentiment", "Fundamentals"]
    )

    with rationale_tab:
        if st.button("Generate structured rationale", key="rationale_run"):
            with st.spinner("Building rationale..."):
                try:
                    result = run_async(
                        lambda client: client.run_rationale(
                            ticker, period=period, interval=interval
                        )
                    )
                    st.session_state[f"rationale_{ticker}"] = result
                except Exception as exc:
                    st.error(f"Rationale failed: {exc}")
        rationale = _cached_result(f"rationale_{ticker}")
        if rationale:
            st.markdown(f"### {rationale.get('signal', 'UNKNOWN')}")
            st.progress(
                min(max(float(rationale.get("confidence", 0)), 0.0), 1.0),
                text=f"Confidence: {float(rationale.get('confidence', 0)):.0%}",
            )
            st.write(rationale.get("thesis", ""))
            st.caption(f"Source: {rationale.get('source', 'deterministic')}")
            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**Key factors**")
                for item in rationale.get("key_factors", []):
                    st.write(f"• {item}")
            with col2:
                st.markdown("**Risks**")
                for item in rationale.get("risks", []):
                    st.warning(item)
            st.markdown("**Invalidation conditions**")
            for item in rationale.get("invalidation_conditions", []):
                st.write(f"• {item}")

    with debate_tab:
        if st.button("Run bull / bear / risk debate", key="debate_run"):
            with st.spinner("Debating..."):
                try:
                    result = run_async(
                        lambda client: client.run_debate(
                            ticker, period=period, interval=interval
                        )
                    )
                    st.session_state[f"debate_{ticker}"] = result
                except Exception as exc:
                    st.error(f"Debate failed: {exc}")
        debate = _cached_result(f"debate_{ticker}")
        if debate:
            st.markdown(f"### Consensus: {debate.get('signal', 'UNKNOWN')}")
            st.info(debate.get("judge_summary", ""))
            st.caption(
                f"Confidence: {float(debate.get('confidence', 0)):.0%} | "
                f"Source: {debate.get('source', 'deterministic')}"
            )
            columns = st.columns(3)
            for column, key, label in zip(
                columns,
                ["bull_case", "bear_case", "risk_case"],
                ["🐂 Bull", "🐻 Bear", "🛡️ Risk"],
            ):
                case = debate.get(key, {})
                with column:
                    st.markdown(f"#### {label}")
                    st.caption(case.get("stance", ""))
                    for argument in case.get("arguments", []):
                        st.write(f"• {argument}")
            if debate.get("key_disagreements"):
                st.markdown("**Key disagreements**")
                for item in debate["key_disagreements"]:
                    st.write(f"• {item}")

    with news_tab:
        headlines_raw = st.text_area(
            "Headlines (one per line; leave empty to fetch Yahoo Finance news)",
            key="news_headlines",
            height=100,
        )
        if st.button("Score news sentiment", key="news_run"):
            headlines = [
                line.strip() for line in headlines_raw.splitlines() if line.strip()
            ]
            with st.spinner("Scoring headlines..."):
                try:
                    result = run_async(
                        lambda client: client.score_news(ticker, headlines)
                    )
                    st.session_state[f"news_{ticker}"] = result
                except Exception as exc:
                    st.error(f"News sentiment failed: {exc}")
        news = _cached_result(f"news_{ticker}")
        if news:
            st.markdown(f"### {news.get('signal', 'NEUTRAL')}")
            st.write(news.get("summary", ""))
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Headlines", news.get("analyzed", 0))
            m2.metric("Positive", news.get("positive", 0))
            m3.metric("Negative", news.get("negative", 0))
            m4.metric("Mean score", f"{float(news.get('mean_score', 0)):+.2f}")
            for item in news.get("headlines", []):
                st.write(f"• {item.get('headline')} ({item.get('label')})")
            for caveat in news.get("caveats", []):
                st.caption(f"⚠️ {caveat}")

    with fundamentals_tab:
        if st.button("Run fundamental checklist", key="fundamentals_run"):
            with st.spinner("Loading fundamentals..."):
                try:
                    result = run_async(
                        lambda client: client.get_fundamentals(ticker)
                    )
                    st.session_state[f"fundamentals_{ticker}"] = result
                except Exception as exc:
                    st.error(f"Fundamental analysis failed: {exc}")
        fundamentals = _cached_result(f"fundamentals_{ticker}")
        if fundamentals:
            m1, m2, m3 = st.columns(3)
            m1.metric("Rating", fundamentals.get("rating", "N/A"))
            m2.metric("Score", f"{fundamentals.get('score', 0)} / 100")
            m3.metric(
                "Market cap",
                f"${float(fundamentals.get('market_cap') or 0):,.0f}",
            )
            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**Strengths**")
                for item in fundamentals.get("strengths", []):
                    st.success(item)
            with col2:
                st.markdown("**Weaknesses**")
                for item in fundamentals.get("weaknesses", []):
                    st.warning(item)
            if fundamentals.get("missing_metrics"):
                st.caption(
                    "Missing metrics: " + ", ".join(fundamentals["missing_metrics"])
                )
            for limitation in fundamentals.get("limitations", []):
                st.caption(f"⚠️ {limitation}")


if __name__ == "__main__":
    main()