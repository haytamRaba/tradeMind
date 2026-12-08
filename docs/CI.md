# Continuous integration

TradeMind uses one required GitHub Actions workflow, `.github/workflows/ci.yml`, with independent jobs so the React frontend, Python backend, and security checks can run in parallel. PostgreSQL and Docker checks wait for the backend and frontend builds they depend on. The workflow runs for pushes to `main`, `feat/**`, and `feature/**`, pull requests targeting `main`, and manual dispatch. It intentionally does not use workflow path filters: a required pull-request check must not disappear when a relevant path is overlooked.

## Jobs

| Job | Checks |
| --- | --- |
| Frontend checks | `npm ci`, locked dependency-tree check, and Vite production build. The build runs TypeScript checking first. The repository has no frontend unit/component test framework or configured formatter/linter. |
| Backend checks | Install pinned Python requirements, `pip check`, Python syntax compilation, and non-integration pytest suite. Uploads a JUnit report. |
| PostgreSQL integration | Starts PostgreSQL 16, applies every Alembic migration, starts FastAPI, checks `/health/ready` (which verifies database connectivity), and runs the tests marked `integration`. Uploads a JUnit report. |
| Docker build and smoke test | Validates Compose configuration, builds and starts PostgreSQL, API, and Streamlit dashboard, waits for service health checks, then probes API readiness and Streamlit health. Logs are included when startup fails. |
| Security checks | Bandit scans Python source, pip-audit checks pinned Python dependencies, and Gitleaks scans the repository for committed secrets. Findings fail the workflow. |

No deploy step runs in CI. A failed required job blocks the workflow and prevents dependent jobs from starting.

## Run checks locally

From the repository root:

```powershell
# Backend unit and API checks
python -m pip install -r requirements.txt
python -m pip check
python -m compileall -q app frontend migrations scripts tests
python -m pytest -m "not integration" -q

# End-to-end research/trading checks (use in-memory SQLite fixtures)
python -m pytest -m integration -q

# Frontend locked install, TypeScript check, and production build
Push-Location frontend
npm ci
npm ls --depth=0
npm run build
Pop-Location

# Database-backed integration checks
docker compose up -d postgres
$env:DATABASE_URL = "postgresql+psycopg2://trademind:trademind@localhost:5432/trademind"
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Full Docker stack smoke test (in another terminal)
docker compose up --build --detach --wait
Invoke-WebRequest http://127.0.0.1:8000/health/ready
Invoke-WebRequest http://127.0.0.1:8501/_stcore/health
docker compose down --volumes
```

The PostgreSQL URL above uses the `psycopg2` driver supplied by `psycopg2-binary` in `requirements.txt`. For the API, `/health` is a liveness check and `/health/ready` verifies PostgreSQL access. The dashboard exposes `/_stcore/health`.

## Configuration

The CI PostgreSQL service uses disposable credentials (`trademind` / `trademind`) defined in the workflow. It needs no repository secrets. Optional integrations such as OpenAI narration, Telegram, and alert webhooks are not configured in CI; tests should use deterministic inputs and mocks for these external services.

For local runs, configure the database with `DATABASE_URL` or `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, and `DB_NAME`. Optional runtime settings such as `API_KEY`, `OPENAI_API_KEY`, `TELEGRAM_BOT_TOKEN`, and `ALERT_WEBHOOK_URL` belong in a local `.env` or a secret store; do not commit credentials. Compose supplies its own local PostgreSQL URL.

## Test reports and failures

Backend jobs publish `backend-unit-test-report` and `backend-integration-test-report` JUnit XML artifacts, including on failure when the file was produced. Open the failed job log to see the failing assertion or migration command. For the Docker job, Compose logs are printed automatically on failure. A dependency audit can fail after an upstream advisory is published; update the affected pinned requirement and rerun the checks before merging.

## Adding tests

Add backend tests under `tests/`. Use the `db_session` fixture for isolated SQLite persistence tests. Mark a test `@pytest.mark.integration` when it exercises a complete application workflow; CI runs these separately. Avoid requiring live market-data, LLM, messaging, or webhook services in tests.

The React application currently has no test runner or component-testing dependencies. `npm run build` provides its TypeScript and production-bundle check. When meaningful component behavior needs coverage, introduce a test runner and add real rendering/interaction tests rather than placeholder tests. Python modules under `frontend/` are included in backend syntax validation; Streamlit UI behavior currently has no dedicated automated test suite.
