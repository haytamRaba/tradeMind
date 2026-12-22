"""TradeMind market-data API application.

Imports: uvicorn (ASGI server), tests/test_market_data_api.py (TestClient)
Exports: FastAPI app instance with health endpoints
Data: Returns JSON health status objects
User instruction: complete all phases in plan.md
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.routes.agents import router as agent_router
from app.api.routes.alerts import router as alert_router
from app.api.routes.backtests import router as backtest_router
from app.api.routes.demo import router as demo_router
from app.api.routes.limit_orders import router as limit_orders_router
from app.api.routes.insights import router as insight_router
from app.api.routes.morocco_market import router as morocco_market_router
from app.api.routes.market_data import router
from app.api.routes.portfolios import router as portfolio_router
from app.api.routes.stream import router as stream_router
from app.api.routes.symbols import router as symbol_router
from app.api.routes.telegram import router as telegram_router
from app.api.routes.analysis import router as analysis_router
from app.api.routes.auto_trading import router as auto_trading_router
from app.config import get_settings
from app.database.session import get_db
from app.middleware.logging import CorrelationIDMiddleware, setup_logging
from app.middleware.metrics import setup_metrics
from app.middleware.security import add_security_middleware
from app.scheduler.research import ScheduledResearchRunner
from app.scheduler.paper_limits import PaperLimitRunner

settings = get_settings()

# Setup structured logging
setup_logging(settings.log_level)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start opt-in background jobs and stop them cleanly on shutdown."""
    scheduler = ScheduledResearchRunner(settings)
    scheduler.start()
    paper_limits = PaperLimitRunner(settings)
    paper_limits.start()
    app.state.scheduler = scheduler
    try:
        yield
    finally:
        await paper_limits.stop()
        await scheduler.stop()


app = FastAPI(
    title=settings.project_name,
    version="0.1.0",
    lifespan=lifespan,
)

# Enable CORS for local/configured web frontends
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add correlation ID middleware
app.add_middleware(CorrelationIDMiddleware)

# Add security middleware (rate limiting, API key auth, sanitization)
add_security_middleware(app)

# Add Prometheus metrics
setup_metrics(app)

app.include_router(router, prefix=settings.api_v1_prefix)
app.include_router(agent_router, prefix=settings.api_v1_prefix)
app.include_router(symbol_router, prefix=settings.api_v1_prefix)
app.include_router(backtest_router, prefix=settings.api_v1_prefix)
app.include_router(demo_router, prefix=settings.api_v1_prefix)
app.include_router(limit_orders_router, prefix=settings.api_v1_prefix)
app.include_router(portfolio_router, prefix=settings.api_v1_prefix)
app.include_router(alert_router, prefix=settings.api_v1_prefix)
app.include_router(insight_router, prefix=settings.api_v1_prefix)
app.include_router(morocco_market_router, prefix=settings.api_v1_prefix)
app.include_router(stream_router, prefix=settings.api_v1_prefix)
app.include_router(telegram_router, prefix=settings.api_v1_prefix)
app.include_router(analysis_router, prefix=settings.api_v1_prefix)
app.include_router(auto_trading_router, prefix=settings.api_v1_prefix)


@app.get("/health", tags=["Health"])
async def health_check():
    """Basic liveness probe."""
    return {"status": "healthy", "service": "trademind-api"}


@app.get("/health/ready", tags=["Health"])
def readiness_check(response: Response, session: Session = Depends(get_db)):
    """Readiness probe - checks database connectivity."""
    try:
        session.execute(text("SELECT 1"))
        return {
            "status": "ready",
            "database": "connected",
            "auth_required": bool(settings.api_key),
        }
    except Exception as e:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not ready", "database": "disconnected", "error": str(e)}


@app.get(f"{settings.api_v1_prefix}/system/status", tags=["Health"])
def system_status(session: Session = Depends(get_db)):
    """Non-secret operational status and risk configuration for the dashboard."""
    db_ok = True
    try:
        session.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "ready" if db_ok else "degraded",
        "database": "connected" if db_ok else "disconnected",
        "auth_required": bool(settings.api_key),
        "telegram_configured": bool(settings.telegram_bot_token and settings.telegram_chat_id),
        "openai_configured": bool(settings.openai_api_key),
        "scheduled_research_enabled": settings.scheduled_research_enabled,
        "scheduled_research_tickers": settings.scheduled_research_ticker_list,
        "scheduled_research_interval_minutes": settings.scheduled_research_interval_minutes,
        "paper_initial_cash": settings.paper_initial_cash,
        "risk_limits": {
            "max_risk_per_trade_pct": settings.max_risk_per_trade_pct,
            "max_position_pct": settings.max_position_pct,
            "max_portfolio_exposure_pct": settings.max_portfolio_exposure_pct,
            "max_daily_loss_pct": settings.max_daily_loss_pct,
            "max_open_positions": settings.max_open_positions,
            "max_correlation": settings.max_correlation,
        },
    }


@app.get("/health/live", tags=["Health"])
async def liveness_check():
    """Kubernetes liveness probe."""
    return {"status": "alive"}
