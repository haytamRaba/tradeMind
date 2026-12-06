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
│  (Yahoo Finance)│     │  (4 Strategies) │     │  (Paper Broker) │
└─────────────────┘     └─────────────────┘     └─────────────────┘
        │                       │                       │
        ▼                       ▼                       ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  PostgreSQL/    │     │  Strategy       │     │  Risk Validator │
│  SQLite (test)  │     │  Engine         │     │  Position Sizer │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

## Current State (Phases 1–4 Complete)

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

## Phase 2: Agent Pipeline Enhancement (Complete)

### 2.1 Runnable CLI Demo Script
- [x] Create `scripts/run_agent_pipeline.py` using SQLite in-memory
- [x] Demonstrate full flow: seed data → research → execute → monitor
- [x] Add argparse for ticker/period/interval
- [x] Output structured JSON + human-readable logs

### 2.2 Test Enhancement
- [x] Add integration test for full pipeline (data→research→trade→monitor)
- [x] Add test for protective stop triggering
- [x] Add test for daily loss limit enforcement
- [x] Add test for idempotent replay behavior

### 2.3 Actions Demo Output
- [x] Run pipeline and capture output to `actions_demo.txt`
- [x] Document each step with timestamps and decisions

## Phase 3: Production Hardening

### 3.1 Database & Migrations
- [x] Verify Alembic migrations work with PostgreSQL
- [x] Add indexes for common query patterns
- [x] Add connection pooling configuration

### 3.2 Error Handling & Observability
- [x] Structured logging (JSON format) - app/middleware/logging.py
- [x] Request tracing (correlation IDs) - X-Correlation-ID header
- [x] Health check endpoints with dependency status (/health, /health/ready, /health/live)
- [x] Metrics exposure (Prometheus format) - /metrics endpoint, app/middleware/metrics.py

### 3.3 Security
- [x] Input sanitization on all endpoints - app/middleware/security.py
- [x] Rate limiting on market data endpoints - app/middleware/security.py
- [x] API key authentication for agent endpoints - app/middleware/security.py
- [x] Secrets management (no hardcoded credentials) - .env.example template, pydantic-settings

### 3.4 Deployment
- [x] Dockerfile with multi-stage build
- [x] docker-compose.yml for local dev (PostgreSQL + app + streamlit)
- [x] GitHub Actions CI pipeline (.github/workflows/ci.yml)
- [x] Production deployment docs (DEPLOYMENT.md)

## Phase 4: Advanced Features

### 4.1 Strategy Expansion
- [x] Add Bollinger Bands strategy
- [x] Add Volume-Weighted strategies
- [x] Strategy backtesting framework
- [x] Strategy parameter optimization

### 4.2 Portfolio Management
- [x] Multi-portfolio support
- [x] Portfolio rebalancing agent
- [x] Risk parity allocation
- [x] Correlation-based position limits

### 4.3 Real-time & Streaming
- [x] WebSocket market data feed
- [x] Real-time position monitoring
- [x] Alert system (persisted history + generic JSON webhook for Slack/Discord)
- [x] Scheduled research runs (opt-in background runner)

### 4.4 LLM Integration
- [x] Structured output parsing for trade rationale
- [x] Multi-agent debate for consensus
- [x] News sentiment integration
- [x] Fundamental analysis agent

## Phase 5: Streamlit Frontend

### 5.1 Core Dashboard Pages
- [x] **Market Data Explorer** - Search tickers, view OHLCV charts with indicators (SMA, RSI, MACD, ATR)
- [x] **Research Agent UI** - Run analysis, view strategy votes, evidence, and AI narration
- [x] **Paper Trading Dashboard** - Portfolio overview, positions, P&L, order history
- [x] **Risk Monitor** - Exposure limits, daily loss tracker, position sizing calculator
- [x] **History & Performance** - Order history, P&L charts, CSV export

### 5.2 Interactive Features
- [x] Real-time chart updates (Plotly) with indicator overlays
- [x] One-click research run with progress indicator
- [x] Trade execution modal with risk preview (quantity, stop, target)
- [x] Historical backtest visualizer for strategies
- [x] WebSocket live price feed for watched tickers

### 5.3 Architecture Integration
- [x] Streamlit app calls FastAPI endpoints via httpx
- [x] Shared config (Settings) between FastAPI and Streamlit
- [x] Authentication via API key in sidebar
- [x] Session state for multi-page navigation
- [x] Caching with st.cache_data for market data calls

### 5.4 File Structure Addition
```
tradeMind/
├── frontend/                    # Streamlit app (NEW)
│   ├── app.py                   # Main entry point
│   ├── pages/
│   │   ├── 1_📊_Market_Data.py
│   │   ├── 2_🔬_Research.py
│   │   ├── 3_📈_Trading.py
│   │   ├── 4_⚠️_Risk.py
│   │   ├── 5_📜_History.py
│   │   └── 6_🧪_Backtest.py
│   ├── components/
│   │   ├── charts.py            # Plotly chart components
│   │   ├── forms.py             # Reusable form components
│   │   ├── live_feed.py         # WebSocket HTML/JS widgets
│   │   └── metrics.py           # KPI cards, progress bars
│   ├── services/
│   │   ├── api_client.py        # httpx client for FastAPI
│   │   └── cache.py             # Streamlit caching wrappers
│   └── config.py                # Streamlit-specific settings
├── requirements.txt             # Add streamlit, plotly
└── docker-compose.yml           # Add streamlit service
```

### 5.5 Frontend Components
- [x] Create `frontend/components/forms.py` - Reusable form components
- [x] Create `frontend/components/metrics.py` - KPI cards, progress bars

## File Structure

```
tradeMind/
├── app/
│   ├── agents/
│   │   ├── research_agent/     # Research pipeline
│   │   ├── trading_agent/      # Paper trading execution
│   │   ├── debate/             # Bull/bear/risk debate
│   │   ├── news/               # Deterministic news sentiment
│   │   ├── fundamental/        # Fundamental checklist agent
│   │   ├── rationale/          # Structured trade rationale
│   │   └── shared/             # LLM narrator + structured parsing
│   ├── alerts/                 # Alert persistence and webhooks
│   ├── analysis/               # Technical indicators
│   ├── api/                    # FastAPI routes & schemas
│   ├── backtesting/            # Event-driven engine + optimizer
│   ├── config.py               # Pydantic settings
│   ├── database/               # Models, repositories, session
│   ├── execution/              # Paper broker, order repos
│   ├── market_data/            # Provider, validation, service, symbol catalog
│   ├── portfolio/              # Correlation, risk parity, rebalancing
│   ├── risk/                   # Limits, sizing, validator
│   ├── scheduler/              # Opt-in scheduled research runner
│   └── strategies/             # 6 strategies + engine
├── frontend/                    # Streamlit app (NEW)
│   ├── app.py                   # Main entry point
│   ├── pages/                   # Multi-page dashboard
│   ├── components/              # Reusable UI components
│   ├── services/                # API client, caching
│   └── config.py                # Streamlit settings
├── migrations/                  # Alembic migrations
├── scripts/                     # CLI entry points
├── tests/                       # Unit + API tests
├── .env                         # Local config
├── requirements.txt
└── plan.md                      # This file
```

## Key Technical Decisions

| Decision | Rationale |
|----------|-----------|
| SQLite for tests, PostgreSQL for prod | Fast CI, production parity |
| Idempotent upserts (ON CONFLICT) | Safe re-fetch, no duplicates |
| Deterministic research first | Reproducible, testable, no API costs |
| Whole-share position sizing | Realistic paper trading |
| Consensus voting (2/6 strategies) | Reduces false signals |
| Idempotency keys on all orders | Safe retry, exactly-once semantics |

## Next Steps (Priority Order)

1. **Create runnable demo script** (`scripts/run_agent_pipeline.py`) ✅
2. **Enhance tests** with integration coverage ✅
3. **Run pipeline** and save output to `actions_demo.txt` ✅
4. **Add Docker** support for local development (docker-compose.yml) ✅
5. **Set up CI/CD** with GitHub Actions ✅
6. **Document API** with OpenAPI/Swagger improvements ✅
7. **Build Streamlit frontend** (Phase 5) - Market Data, Research, Trading, Risk, History, Backtest dashboards ✅
8. **Add remaining frontend components** - forms.py, metrics.py, live_feed.py ✅
9. **Add docker-compose.yml** with streamlit service ✅
10. **Install streamlit/plotly** in venv and test integration ✅
11. **Optional next iteration**: live brokerage integration, richer news providers, and portfolio-level scheduled rebalancing.

## Commands Reference

```bash
# Run tests
source .venv/Scripts/activate && python -m pytest tests/ -v

# Run demo pipeline
python scripts/run_agent_pipeline.py --ticker MSFT --period 1mo --interval 1d

# Start API server
source .venv/Scripts/activate && uvicorn app.main:app --reload

# Start Streamlit frontend (in separate terminal)
source .venv/Scripts/activate && streamlit run frontend/app.py

# Run migrations
alembic upgrade head

# Create migration
alembic revision --autogenerate -m "description"

# Docker compose (all services)
docker-compose up -d
```

## Dependencies

```
# Backend (FastAPI)
fastapi
uvicorn
sqlalchemy
psycopg2-binary
pydantic
pydantic-settings
python-dotenv
httpx
yfinance
pandas
numpy
alembic
pytest
pytest-asyncio

# Frontend (Streamlit)
streamlit
plotly
```