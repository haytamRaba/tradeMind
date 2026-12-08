# TradeMind Agent Pipeline - Build Plan

## Project Overview

TradeMind is a FastAPI-based trading agent platform with:
- **Market Data Service**: Fetches, validates, and persists OHLCV data from Yahoo Finance
- **Research Agent**: Analyzes market data using 6 technical strategies (MA Crossover, RSI Mean Reversion, MACD Momentum, Trend Following, Bollinger Bands, Volume-Weighted)
- **Trading Agent**: Executes paper trades with deterministic risk validation
- **Risk Engine**: Position sizing, daily loss limits, max positions, exposure caps, correlation limits
- **Paper Trading**: Multi-portfolio simulated broker with idempotent orders and protective stop monitoring
- **Backtesting**: Event-driven strategy simulation and grid-search parameter optimization
- **Explainability**: Optional structured LLM rationale, bull/bear/risk debate, news sentiment, and fundamental checklist
- **Streamlit Dashboard**: Ticker dropdowns, charts, backtest visualizer, alerts, and WebSocket live feeds

## Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  Market Data    │────▶│  Research Agent │────▶│  Trading Agent  │
│  (Yahoo Finance)│     │  (6 Strategies) │     │  (Paper Broker) │
└─────────────────┘     └─────────────────┘     └─────────────────┘
        │                       │                       │
        ▼                       ▼                       ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  PostgreSQL/    │     │  Strategy       │     │  Risk Validator │
│  SQLite (test)  │     │  Engine         │     │  Position Sizer │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

## Current State (Phases 1–5 Complete)

✅ **Completed Components:**
- FastAPI app with market data, agent, backtest, portfolio, alert, and WebSocket routes
- Yahoo Finance provider with validation
- SQLite/PostgreSQL dual-dialect repositories (idempotent upserts)
- 6 technical strategies + consensus engine
- Research agent with deterministic + OpenAI narration
- Trading agent with multi-portfolio paper broker
- Risk validator + position sizer + correlation guard
- Event-driven backtester and parameter optimizer
- Symbol catalog with persisted ticker selectors
- Optional rationale, debate, news-sentiment, and fundamental agents
- 83 passing tests (unit + API + integration)
- Alembic migrations for market data, paper trading, indexes, and alerts
- Docker + docker-compose for local dev
- Streamlit frontend (6 pages)
- API key auth, rate limiting, security headers, Prometheus metrics

## Phase 6: Multi-Method Market Analysis Ensemble (NEW)

Goal: analyze markets using ALL methods → final BUY/HOLD/SELL with confidence score.

- **6.1 Fundamental analysis agent** — P/E, P/B, EPS growth, revenue growth, debt/equity from Yahoo Finance info
- **6.2 Sentiment analysis agent** — news headline sentiment via Yahoo Finance + existing YahooNewsProvider
- **6.3 Macro regime agent** — interest rates, inflation proxy, VIX, sector rotation proxy
- **6.4 ML ensemble agent** — feature-engineered price/volume, direction classifier (random forest / logistic)
- **6.5 Order-flow / volume-profile agent** — VWAP, volume spikes, relative volume
- **6.6 Ensemble aggregator** — weighted vote across all methods → final BUY/HOLD/SELL + confidence score
- **6.6 `analysis_signals` table** — store per-method signals and ensemble result per ticker per run
- **6.6 API endpoints**: `GET /analysis/{ticker}`, `GET /analysis/scan` (batch scan watchlist), `GET /analysis/signals`

## Phase 7: Automatic Execution Agent (NEW)

Goal: agent that can buy/sell automatically with safety guards.

- **7.1 AutoTrader service** — polls ensemble signals, validates vs risk limits, executes paper trades
- **7.1 Safety guards**: kill switch, max daily trades, max open positions, cooldown between trades per ticker, dry-run/paper-only mode, enable/disable toggle
- **7.1 Scheduler** — run at configurable interval (default: every 15 min during market hours)
- **7.1 Execution log + audit trail** — every auto-decision: why buy/sell/hold, which methods voted, confidence
- **7.1 API**: `POST /auto-trading/enable`, `POST /auto-trading/disable`, `GET /auto-trading/status`, `POST /auto-trading/kill-switch`, `GET /auto-trading/decisions`

## Phase 8: Telegram Daily Reports (NEW)

Goal: send a report every day to Telegram.

- **8.1 TelegramNotifier service** — Telegram Bot API `sendMessage` (markdown v2), non-blocking, retries
- **8.1 Config**: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (env vars, no hardcoded secrets)
- **8.1 Daily summary at market close** — portfolio P&L, open positions, today's trades, signals generated, top BUY/HOLD/SELL targets, active alerts
- **8.1 On-demand report** — `POST /telegram/send-report`, `POST /telegram/test`
- **8.1 Scheduled daily job** — runs at configurable time (default market close)

## Phase 9: React Frontend (NEW)

Goal: replace Streamlit with React to see all progress and targeted stocks.

- **9.1 Scaffold** — Vite + React + TypeScript + Tailwind CSS, connect to FastAPI via fetch with API key auth
- **9.1 Dashboard** — portfolio overview (equity, P&L, cash), today's activity, auto-trading status/kill switch
- **9.1 Watchlist / Targeted Stocks** — table of watched tickers with latest ensemble signal (BUY/HOLD/SELL), confidence, price, change; filter by signal
- **9.1 Trading** — positions, open orders, order history, execute trade modal with risk preview
- **9.1 Research** — per-ticker multi-method analysis detail (all method votes + ensemble)
- **9.1 Backtest** — strategy results visualizer
- **9.1 Settings** — Telegram config, auto-trading toggle, risk limits, watchlist management

## Next Steps (Priority Order)

1. ✅ Update plan.md (this document) — done
2. ✅ Telegram notifier + config + daily report (Phase 8) — done
   - `app/notifications/telegram.py`, `app/notifications/daily_report.py`
   - `app/api/routes/telegram.py` (`POST /api/v1/telegram/test`, `POST /api/v1/telegram/send-report`)
3. ✅ Multi-method analysis ensemble + signals table (Phase 6) — done
   - `app/analysis/` (ensemble, fundamental, sentiment, macro, ml, orderflow, signals, service)
   - `app/database/models.py` + `migrations/versions/0004_analysis_signals.py`
   - `app/api/routes/analysis.py` (`GET /api/v1/analysis/{ticker}`, `GET /api/v1/analysis/scan`)
4. ✅ Auto-trading agent with safety guards (Phase 7) — done
   - `app/auto_trading/auto_trader.py` (kill switch, dry-run, max daily trades, cooldown, max positions)
   - `app/api/routes/auto_trading.py` (status, enable, disable, kill-switch, configure, run-cycle, decisions)
5. ✅ React frontend + unslop redesign + live charts (Phase 9) — done
   - `frontend/` (Vite + React + TypeScript + Tailwind): sidebar + fluid content layout; Dashboard, Watchlist, Analysis, AutoTrading, Telegram, Settings pages
   - `frontend/src/components/TickerSelector.tsx` — debounced (150ms) search over ALL symbols with names from `/api/v1/symbols`, custom ticker entry, keyboard nav
   - `frontend/src/components/{SignalBadge,KPICard,Card,SectionHeader,Sidebar,StockChart}.tsx` — shared design-system components; StockChart = no-dependency SVG area/line chart
   - `frontend/src/index.css` — design system (graphite neutral ramp, 3 text roles, 1 accent, 4px spacing, nested radius, tabular nums, no gradients/glows/emoji)
   - Charts: Analysis page shows live price chart for the selected ticker (the moment); Dashboard shows a live sparkline for the first held position
   - `api.history(ticker)` added (GET /api/v1/market-data/{ticker}/history)
   - `npx tsc --noEmit` and `npm run build` both pass
   - Analysis page fixed: `TickerSelector` now keeps local typing separate from confirmed selection (no analysis on every keystroke), and `run` uses an `AbortController` to cancel in-flight requests when the ticker changes — page no longer shows empty/racing results
6. ✅ Tests + coverage 80%+ — backend: 129 tests passing; frontend builds cleanly (no test runner configured yet)

All phases complete. Production considerations (opt-in, not yet implemented):
- Live brokerage integration (paper-only today) + real brokerage credentials
- `scheduler.py` polling loop for auto-trading cycles (currently triggered manually via /run-cycle)
- Persistent auto-trader state across server restarts (currently in-session config)
- `requirements.txt`: add scikit-learn if a trained ML model is desired (current ML is a from-scratch logistic regression using numpy)
- Frontend unit/E2E tests (no runner configured; add vitest + @testing-library or Playwright if desired)

## File Structure Additions

```
tradeMind/
├── app/
│   ├── analysis/                 # NEW: multi-method ensemble
│   │   ├── ensemble.py           # NEW: weighted vote aggregator
│   │   ├── fundamental.py        # NEW: fundamental agent
│   │   ├── sentiment.py          # NEW: sentiment agent (reuse news)
│   │   ├── macro.py              # NEW: macro regime agent
│   │   ├── ml.py                 # NEW: ML direction classifier
│   │   ├── orderflow.py          # NEW: volume/order-flow agent
│   │   └── signals.py            # NEW: signals repository + models
│   ├── auto_trading/             # NEW: automatic execution
│   │   ├── auto_trader.py        # NEW: AutoTrader service
│   │   ├── scheduler.py          # NEW: polling scheduler
│   │   └── guards.py             # NEW: kill switch, limits, cooldown
│   ├── notifications/            # NEW: Telegram
│   │   ├── telegram.py           # NEW: TelegramNotifier
│   │   └── daily_report.py       # NEW: daily summary builder + scheduler
│   ├── agents/
│   │   ├── research_agent/       # (existing)
│   │   └── trading_agent/        # (existing)
│   ├── api/
│   │   ├── routes/
│   │   │   ├── analysis.py       # NEW
│   │   │   ├── auto_trading.py   # NEW
│   │   │   └── telegram.py       # NEW
│   │   └── schemas/
│   │       ├── analysis.py       # NEW
│   │       ├── auto_trading.py   # NEW
│   │       └── telegram.py       # NEW
│   ├── database/
│   │   └── models.py             # add AnalysisSignal model (+ migration)
│   ├── config.py                 # add TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, auto-trading flags
│   ├── execution/                # (existing paper trading)
│   ├── market_data/              # (existing)
│   ├── portfolio/                # (existing)
│   ├── risk/                     # (existing)
│   ├── scheduler/                # (existing scheduled research)
│   ├── strategies/               # (existing 6 strategies)
│   └── main.py                   # wire new routers + notifier lifespan
├── frontend/                     # REPLACE Streamlit with React (Phase 9)
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/             # API client
│   │   ├── types.ts
│   │   └── App.tsx
│   ├── package.json
│   ├── vite.config.ts
│   └── tailwind.config.js
├── migrations/                   # + new migration for analysis_signals
├── scripts/
├── tests/
├── .env                          # add TELEGRAM_* and auto-trading vars
├── requirements.txt              # add scikit-learn, python-telegram-bot (or httpx)
└── plan.md                       # this file
```

## Key Technical Decisions

| Decision | Rationale |
|----------|-----------|
| SQLite for tests, PostgreSQL for prod | Fast CI, production parity |
| Deterministic research first | Reproducible, testable, no API costs |
| Paper-only auto trading | No real money risk; live brokerage is opt-in later |
| Kill switch + dry-run toggle | Prevents runaway auto-execution |
| Telegram Bot API via httpx | No extra dependency; works everywhere |
| Analysis signals stored per run | Audit trail + frontend can show history |
| React + Vite + Tailwind | Modern, fast, replaces Streamlit |

## Commands Reference

```bash
# Run tests
source .venv/Scripts/activate && python -m pytest tests/ -v

# Start API server
source .venv/Scripts/activate && uvicorn app.main:app --reload

# Run migrations
alembic upgrade head

# Create migration
alembic revision --autogenerate -m "description"

# Docker compose (all services)
docker-compose up -d

# React frontend (Phase 9)
cd frontend && npm install && npm run dev
```
