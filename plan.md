# TradeMind Agent Pipeline - Build & Upgrade Plan

## Project Overview

TradeMind is a FastAPI + React + TypeScript trading research and paper-trading platform with:
- **Market Data Service**: Fetches, validates, and persists OHLCV data from Yahoo Finance (`1m`–`3mo` intervals, timeframe presets)
- **Research Agent**: Analyzes market data using 6 deterministic technical strategies (MA Crossover, RSI Mean Reversion, MACD Momentum, Trend Following, Bollinger Bands, Volume-Weighted) + optional OpenAI narration
- **Multi-Method Analysis Ensemble**: Combines Technical, Fundamental, News Sentiment, Macro Regime, ML Direction (numpy logistic regression), and Order-Flow/VWAP into a weighted `BUY` / `HOLD` / `SELL` decision
- **Explainability Agents**: Trade rationale, deterministic Bull/Bear/Risk multi-agent debate, news lexicon sentiment, and fundamental checklist (`deep-research` endpoint)
- **Trading Agent & Paper Broker**: Multi-portfolio simulated broker with idempotent orders, correlation limits, and protective stop/take-profit monitoring
- **Risk Engine**: Position sizing, per-trade risk, daily loss limits, max open positions, portfolio exposure caps, and pairwise correlation guardrails
- **Auto-Trading Engine**: Automated watchlist evaluation with kill switch, dry-run mode, cooldowns, max daily trades, and persisted decision audit log
- **Backtesting & Optimizer**: Event-driven causal strategy simulation and Moving Average / RSI parameter grid optimization
- **Notifications & Streams**: Persisted alerts with webhook delivery, Telegram daily reports & test messages, and WebSocket streams (`/ws/market-data`, `/ws/positions`)
- **React Web Dashboard**: Responsive, code-split 9-page UI (`Dashboard`, `Watchlist`, `Analysis`, `Portfolios & Risk`, `Backtesting`, `Auto Trading`, `Alerts & Live`, `Telegram`, `Settings`) + legacy Streamlit dashboard (`frontend/app.py`)

## Architecture

```
┌─────────────────┐     ┌──────────────────────┐     ┌─────────────────┐
│  Market Data    │────▶│  Analysis & Research │────▶│  Trading Agent  │
│  (Yahoo Finance)│     │  (6 Strats + 6-Method│     │  (Paper Broker) │
└─────────────────┘     │   Ensemble + Debate) │     └─────────────────┘
        │               └──────────────────────┘             │
        ▼                          │                         ▼
┌─────────────────┐                ▼                 ┌─────────────────┐
│  PostgreSQL /   │     ┌──────────────────────┐     │  Risk Validator │
│  SQLite (dev)   │     │  AutoTrader & Alerts │     │  Position Sizer │
└─────────────────┘     │  & Telegram Reports  │     │  Corr. Guard    │
                        └──────────────────────┘     └─────────────────┘
```

## Current State (Phases 1–9 Complete)

✅ **Implemented Backend Components:**
- **API & Middleware** ([app/main.py](app/main.py), [app/config.py](app/config.py)): FastAPI app with `CORSMiddleware`, `CorrelationIDMiddleware`, rate limiting & input sanitization (`app/middleware/security.py`), Prometheus `/metrics` (`app/middleware/metrics.py`), `/health`, `/health/ready` (with `auth_required`), and `/api/v1/system/status`.
- **Database & Migrations** ([app/database/session.py](app/database/session.py), [app/database/models.py](app/database/models.py)): Dual-dialect SQLite/PostgreSQL repositories (`Stock`, `HistoricalPrice`, `PaperPortfolio`, `PaperPosition`, `PaperOrder`, `Alert`, `AnalysisSignal`) with 4 Alembic migrations (`0001`–`0004`).
- **Market Data & Symbols** (`app/api/routes/market_data.py`, `app/api/routes/symbols.py`): Validated OHLCV fetch/upsert, timeframe mapping (`1d`..`5y` with fallback to stored history), and auto-seeded 255+ US equity/ETF catalog (`GET /api/v1/symbols`, `POST /api/v1/symbols/sync`).
- **Multi-Method Analysis Ensemble** (`app/analysis/`, `app/api/routes/analysis.py`): Technical, Fundamental, Sentiment, Macro (cached per request), ML Direction, and Order-Flow agents persisted to `analysis_signals` (`GET /api/v1/analysis/{ticker}`, `GET /api/v1/analysis/scan`, `GET /api/v1/analysis/signals`).
- **Research, Insights & Paper Trading** (`app/api/routes/agents.py`, `app/api/routes/insights.py`, `app/api/routes/portfolios.py`): Research reports, deep-research bundle (rationale, debate, news, fundamentals), multi-portfolio management, correlation matrix, risk-parity weights, whole-share rebalancing, and protective stop monitoring.
- **Backtesting & Optimizer** (`app/backtesting/`, `app/api/routes/backtests.py`): Causal backtester and Moving Average / RSI parameter grid search.
- **Auto-Trading Engine** (`app/auto_trading/auto_trader.py`, `app/api/routes/auto_trading.py`, `app/api/dependencies.py`): `status`, `enable`, `disable`, `kill-switch`, `configure`, `run-cycle`, and persisted in-session `decisions` audit trail + `cooldown_minutes` exposure.
- **Alerts, Telegram & WebSockets** (`app/alerts/`, `app/notifications/`, `app/api/routes/alerts.py`, `app/api/routes/telegram.py`, `app/api/routes/stream.py`): Alert persistence & acknowledgment, Telegram test & daily report populated with recent `AnalysisSignal` entries, scheduled research runner (`app/scheduler/research.py`), and `WS /api/v1/ws/market-data` + `WS /api/v1/ws/positions`.

✅ **Implemented React Frontend (Phase 9 Complete & Redesigned):**
- **Stack & Build** (`frontend/`): Vite + React 18 + TypeScript + Tailwind CSS with `React.lazy` code splitting, Vite `/api` + WebSocket (`ws: true`) + `/health` proxy, and `AbortController` request cancellation.
- **Responsive Shell & Design System** (`frontend/src/index.css`, `frontend/src/components/Sidebar.tsx`, `Button.tsx`, `Badge.tsx`, `Card.tsx`, `Input.tsx`, `StatCard.tsx`, `SectionHeader.tsx`, `Skeleton.tsx`): Crisp financial-ledger light theme (`IBM Plex Sans` + `IBM Plex Mono`, `tabular-nums`), collapsible desktop rail, mobile slide-over drawer, and sticky `TopBar` with live `/health/ready` status, unacknowledged alert badge, and global active portfolio switcher.
- **Interactive Visualization & Search**:
  - `StockChart.tsx` — `640×height` responsive SVG price/area chart with crosshair pointer tooltip (date, OHLC) and timeframe pills (`1D`–`5Y`).
  - `TickerSelector.tsx` — accessible combobox with cached symbol directory, debounced search, and keyboard navigation.
- **All 9 Pages Wired to Backend**:
  1. `Dashboard.tsx` — multi-account KPIs, stop-loss monitor button, interactive chart, auto-trading guard controls, open positions, and recent decisions.
  2. `Watchlist.tsx` — `localStorage`-persisted watchlist, removable chips, presets, ensemble scan, signal filters, and click-through to Analysis.
  3. `Analysis.tsx` — live price chart, 6-method ensemble breakdown, one-click paper trade execution, and deep-research tabs (Strategies, Rationale, Bull/Bear/Risk Debate, News Sentiment, Fundamentals Checklist).
  4. `Portfolios.tsx` — create/switch named portfolios, order history ledger, 6-month return correlation matrix, and equal / risk-parity rebalance planner + executor.
  5. `Backtests.tsx` — strategy backtester (`consensus` + 6 strategies), equity curve SVG, trade log, and Moving Average / RSI grid optimizer.
  6. `AutoTrading.tsx` — status/guards synced from backend, parameter configuration form, manual cycle trigger, and decision audit trail.
  7. `Alerts.tsx` — persisted alerts filter & acknowledge + live WebSocket market-data ticker stream console.
  8. `Telegram.tsx` — bot readiness badge, test message sender, and daily portfolio report sender with preview.
  9. `Settings.tsx` — `localStorage` `X-API-Key` manager, `/api/v1/system/status` diagnostics, symbol catalog sync, and active risk limits table.

✅ **Current Verification Baseline:**
- Backend test suite: **133 passing tests** (`python -m pytest -q`, including `tests/test_system_and_fixes.py`).
- Frontend build: `tsc && vite build` passes cleanly with zero errors.

---

## Roadmap: Day-Trader Skill Gap Analysis & Next Phases (Phases 10–14)

Comparison against [`Jakeschincariol/day-trader-skill`](https://github.com/Jakeschincariol/day-trader-skill) (11 modular trading skills) identified the following missing capabilities to add to TradeMind backend and web UI:

### Phase 10: Market Clock, Full Universe & Intraday Setups (`trader-scanner` + `trader-alerts` clock)
Goal: Know exact NYSE session state and scan both full US equity universes and intraday setups.

- **10.1 NYSE Market Clock & Calendar (`app/market_data/clock.py`, `GET /api/v1/market/clock`)**
  - Compute `America/New_York` market state (`PRE_MARKET`, `OPEN`, `AFTER_HOURS`, `CLOSED`), countdown to next open/close, NYSE 2026–2027 holidays, and 1:00 PM ET early-close calendar.
  - Display live market session pill (`OPEN` / `CLOSED` + ET time) in `TopBar` (`Sidebar.tsx`) and `Alerts.tsx`.
- **10.2 Full US Symbol Universe Sync (`app/market_data/universe.py`, `POST /api/v1/symbols/sync-universe`)**
  - Fetch Nasdaq Trader `nasdaqlisted.txt` and `otherlisted.txt` (~5,900 US common stocks, ordinary shares, and ADRs) into `stocks` with liquidity metadata (`min_price`, `min_volume` filters).
- **10.3 Daily Setup & Intraday ORB Scanners (`app/analysis/scanners.py`, `GET /api/v1/scanner/daily`, `GET /api/v1/scanner/orb`)**
  - **Daily pre-market setups**: 20-day closing-high breakout, bull flag, reclaimed 20-day SMA, oversold (RSI), and oversold bounce.
  - **Intraday Opening-Range Breakout (ORB)** scanner on 5-minute bars (configurable opening range e.g. 15m, % above OR high, relative volume confirmation).
  - Upgrade `Watchlist.tsx` with Scanner Mode tabs: **Ensemble Scan** | **Daily Setups** | **Intraday ORB**.

### Phase 11: Intraday Entry Timer, Pre-Trade Exit Planner & Time Machine (`trader-entry`, `trader-exit`, `trader-timemachine`)
Goal: Time bar-close entries, pre-define R-multiple exits, and Monte-Carlo-test every trade plan before risking capital.

- **11.1 Intraday Entry Timer (`app/strategies/entry_timer.py`, `GET /api/v1/scanner/entry/{ticker}`)**
  - Evaluate completed `1m` or `5m` bars against an ORB high or custom structural price `level` (rejects unclosed mid-bar wicks) + optional relative volume threshold (`min_volume_x`).
  - Return explicit state (`NOT_OPEN_YET`, `WAITING` with distance `%`/`$`, `TRIGGERED` with bar timestamp & close price, `EXPIRED`).
  - Add **Entry Timer** live tracker panel in `Analysis.tsx` & `Alerts.tsx` (with WebSocket bar updates).
- **11.2 Pre-Trade Exit Plan Builder (`app/risk/exit_planner.py`, `POST /api/v1/paper-trading/exit-plan`)**
  - Compute structured exit plans *before* order entry:
    - Stop modes: `or-mid`, `or-low`, `atr:K`, `pct:X`, or custom price.
    - Target modes: `1R`, `2R`, `3R`, or custom price + `flat_by` time (default `15:55 ET`).
    - Validate stop < entry < target, minimum spread/noise distance, `$ risk/share`, and `reward:risk` ratio.
- **11.3 Time Machine Monte Carlo & Historical Setup Replay (`app/backtesting/timemachine.py`, `POST /api/v1/backtests/{ticker}/timemachine`)**
  - Given `{entry, stop, target, entry_time, flat_by, replays=10000, seed=19}`:
    - Bootstrap 10,000 intraday paths from the ticker's last 60 days of 5-minute bars at that time of day.
    - Re-run the exact rule across all historical sessions in that 60-day window.
    - Return **Target-First %**, **Stop-First %**, **Still-Open-at-Close %**, **Average R**, historical hit record, and percentile fan-chart bands (`p10`, `p25`, `p50`, `p75`, `p90`).
  - Add **Time Machine** tab/section in `Backtests.tsx` and `Analysis.tsx` with an interactive SVG fan chart & probability breakdown.

### Phase 12: Enhanced Risk Gate, Order Tickets, Limit Orders & Custom Price Alerts (`trader-risk`, `trader-budget`, `trader-broker`, `trader-alerts`)
Goal: Enforce human confirmation, day-trade safety rails, limit orders, and user-defined price alerts.

- **12.1 Pre-Flight Risk Gate & 4-Limit Position Sizer (`POST /api/v1/paper-trading/preview`)**
  - Extend `RiskLimits` / `PositionSizer` (`app/risk/`) with:
    - 4 explicit sizing caps (`max_loss_per_trade`, `max_position_pct`, `max_order_value`, `cash_buffer_pct`), reporting which limit bound the share count and refusing stops wider than max risk.
    - Additional risk gates: `min_reward_risk`, `entry_window` (ET hours), `blocked_tickers`, `pdt_guard` (rolling 5-business-day day-trade counter), and duplicate-order fingerprint check.
  - Return a `PASS` / `BLOCK` rule-by-rule scorecard to the UI.
- **12.2 Order Ticket Confirmation, Limit Orders & Flatten (`app/execution/paper_trading.py`, `POST /api/v1/paper-trading/orders/execute`, `POST /api/v1/paper-trading/flatten`)**
  - Add Limit Order (`order_type: "MARKET" | "LIMIT"`, `limit_price`) support to `PaperBroker` & `PaperOrder`.
  - Add direct **Close Position** / **Flatten All** endpoints and buttons on `Dashboard.tsx` and `Portfolios.tsx` + automated `flat_by` close-before-bell option.
  - Add an **Order Ticket Confirmation Modal** in `Analysis.tsx` showing exact shares, limit/entry price, stop-loss, take-profit, max `$ loss at stop`, Time Machine odds (optional), and Risk `PASS/BLOCK` status before submitting.
- **12.3 Custom Price & Market-Bell Alert Rules (`app/alerts/rules.py`, `/api/v1/alerts/rules`)**
  - Add `AlertRule` database model + migration (`0005_alert_rules_and_trader_state.py`) supporting `above`, `below`, `stop`, `target`, `pct_move`, `opening_bell`, and `flat_by_close` rules that trigger once and auto-create persisted `Alert` rows + Telegram/webhook notifications.
  - Add "Create Alert Rule" form and active rules table in `Alerts.tsx`.

### Phase 13: SEC EDGAR Filings, XBRL Earnings Analyst & Congress Trades (`trader-news`, `trader-analyst`, `trader-pelosi`)
Goal: Add authoritative SEC filing catalysts, quarterly financial fundamentals, and congressional disclosure tracking.

- **13.1 SEC EDGAR 8-K Feed & News Catalyst Tagger (`app/agents/news/`, `GET /api/v1/intel/news`)**
  - Add `SEC_USER_AGENT` setting (`app/config.py`) for compliant SEC EDGAR requests.
  - Fetch company 8-K Atom filings alongside Yahoo Finance RSS headlines, tag catalysts (`earnings`, `analyst`, `deal`, `halt`, `regulatory`, `macro`), display `% move vs previous close`, and warn when earnings occur within the holding window.
  - Add a **Morning Briefing / Watchlist News** feed panel in `Watchlist.tsx` / `Alerts.tsx` and upgrade the News tab in `Analysis.tsx`.
- **13.2 SEC EDGAR XBRL Quarterly & TTM Analyst (`app/agents/fundamental/sec_edgar.py`, `GET /api/v1/agents/sec-financials/{ticker}`)**
  - Parse `data.sec.gov/api/xbrl/companyfacts/CIK##########.json` and latest `10-Q` / `10-K` / `8-K Item 2.02` (`EX-99.1` press release).
  - Compute quarter-by-quarter YoY & TTM metrics: Revenue, Gross Margin, Operating Margin, Net Margin, Net Income, Diluted EPS.
  - Render quarterly financial trends & SEC filing links inside `Analysis.tsx` -> **Fundamentals** tab.
- **13.3 Congressional STOCK Act Tracker (`app/intel/congress.py`, `GET /api/v1/intel/congress-trades`)**
  - Download and parse House Clerk `FD.zip` indices and PTR PDFs (who, owner `SP`/`JT`/`DC`/Self, ticker, action, option strike/expiry, trade date, disclosure lag days, amount range) and cross-reference against open paper-portfolio holdings.
  - Add a **Congress Trades** section/view in the React UI with member search and "Held in Portfolio" highlight badges.

### Phase 14: Production Hardening, Persistence & Frontend Testing
- **14.1 Persistent AutoTrader & Scheduler State**: Store `AutoTrader` config, cooldown timestamps, daily trade counts, and decision audit trail in the database (`auto_trader_state` & `auto_trader_decisions` tables) + opt-in market-hours polling loop in `app/scheduler/`.
- **14.2 Optional Live Broker Adapter**: Implement an Alpaca Paper/Live execution adapter behind `BrokerInterface` with explicit confirmation gates and environment-only credentials.
- **14.3 Frontend Automated Testing**: Add `vitest` + `@testing-library/react` component tests and Playwright responsive E2E checks across `320px`, `768px`, `1024px`, and `1440px` viewports.

---

## Current File Structure

```text
tradeMind/
├── app/
│   ├── agents/
│   │   ├── debate/agent.py             # Deterministic bull/bear/risk debate
│   │   ├── fundamental/agent.py        # Fundamental checklist agent
│   │   ├── news/sentiment.py           # Yahoo news + finance lexicon
│   │   ├── rationale/agent.py          # Structured trade rationale
│   │   ├── research_agent/             # 6-strategy technical research report
│   │   ├── shared/                     # Optional OpenAI narrators
│   │   └── trading_agent/              # Paper trade execution wrapper
│   ├── alerts/service.py               # Persisted alerts + optional webhook
│   ├── analysis/
│   │   ├── ensemble.py                 # Weighted 6-method aggregator
│   │   ├── fundamental.py              # Fundamental scoring agent
│   │   ├── indicators.py               # Causal technical indicators
│   │   ├── macro.py                    # Macro regime agent
│   │   ├── ml.py                       # Numpy logistic regression agent
│   │   ├── orderflow.py                # VWAP / volume pressure agent
│   │   ├── sentiment.py                # Sentiment scoring agent
│   │   ├── service.py                  # AnalysisService orchestrator
│   │   └── signals.py                  # AnalysisSignalRepository
│   ├── api/
│   │   ├── dependencies.py             # FastAPI DI + shared AutoTrader state
│   │   ├── routes/                     # agents, alerts, analysis, auto_trading,
│   │   │                               # backtests, insights, market_data,
│   │   │                               # portfolios, stream, symbols, telegram
│   │   └── schemas/                    # Pydantic request/response contracts
│   ├── auto_trading/auto_trader.py     # AutoTrader + safety guards
│   ├── backtesting/                    # Event-driven engine + optimizer
│   ├── database/                       # Models, repositories, session factories
│   ├── execution/                      # PaperBroker, PaperTradingService, repos
│   ├── market_data/                    # Yahoo provider, validation, symbols
│   ├── middleware/                     # Logging, Prometheus metrics, security
│   ├── notifications/                  # TelegramNotifier + daily report builder
│   ├── portfolio/                      # Correlation matrix, risk parity, rebalance
│   ├── risk/                           # RiskLimits, PositionSizer, RiskValidator
│   ├── scheduler/research.py           # Opt-in scheduled research loop
│   ├── strategies/                     # 6 technical strategies + consensus
│   ├── config.py                       # Pydantic BaseSettings
│   └── main.py                         # FastAPI app, CORS, health & system status
├── frontend/
│   ├── src/
│   │   ├── components/                 # Badge, Button, Card, Input, KPICard,
│   │   │                               # SectionHeader, Sidebar/TopBar, SignalBadge,
│   │   │                               # Skeleton, StatCard, StockChart, TickerSelector
│   │   ├── pages/                      # Dashboard, Watchlist, Analysis, Portfolios,
│   │   │                               # Backtests, AutoTrading, Alerts, Telegram, Settings
│   │   ├── services/api.ts             # Typed fetch + WebSocket URL helpers
│   │   ├── types.ts                    # Shared TypeScript interfaces
│   │   ├── index.css                   # Financial-ledger design tokens
│   │   └── App.tsx                     # Code-split shell + global portfolio state
│   ├── package.json
│   ├── tailwind.config.js
│   └── vite.config.ts                  # /api (HTTP + WS) and /health proxy
├── migrations/versions/                # 0001..0004 (plus planned 0005+)
└── tests/                              # 133 passing offline unit & API tests
```

## Key Technical Decisions

| Decision | Rationale |
|----------|-----------|
| SQLite for dev/tests, PostgreSQL for prod | Fast offline CI, production parity |
| Deterministic research first | Reproducible, testable, zero mandatory API costs |
| Paper-only by default + confirmation tickets | Prevents unintended real-capital execution |
| Kill switch + dry-run + risk scorecard | Layered protection against runaway execution |
| Public-data adapters (Yahoo, Nasdaq, SEC EDGAR, House Clerk) | Rich market intelligence without paid data subscriptions |
| Telegram Bot API via httpx | Minimal dependency footprint |
| React + Vite + Tailwind (code-split) | Fast, responsive, replaces legacy Streamlit |

## Commands Reference

```bash
# Run backend tests
.\.venv\Scripts\python.exe -m pytest -q

# Start FastAPI server
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Run Alembic migrations
.\.venv\Scripts\python.exe -m alembic upgrade head

# React frontend dev & production build
cd frontend && npm install && npm run dev
cd frontend && npm run build
```
