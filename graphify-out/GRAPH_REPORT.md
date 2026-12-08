# Graph Report - tradeMind  (2026-12-08)

## Corpus Check
- 182 files · ~69,556 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 13 file(s) not represented in the graph (top: .puml 5, (none) 3, .example 1)

## Summary
- 1907 nodes · 4856 edges · 92 communities (72 shown, 20 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 426 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- React Frontend
- Strategies & Indicators
- Auto-Trading API
- Backtesting Engine
- Portfolio Allocation
- Research Agent
- Market Data API
- Notifications
- Alerts Service
- Symbol Catalog
- Database
- Signal Agents
- Execution Engine
- Scheduler
- Deep Research
- Frontend Tests
- Backend Tests
- GitHub Actions CI
- Streamlit Legacy
- Docker Compose
- Kubernetes
- Cloud Deployment
- Readme Docs
- Plan Roadmap
- Actions Demo
- Requirements
- Community 26
- Community 27
- Community 28
- Community 29
- Community 30
- Community 31
- Community 32
- Community 33
- Community 34
- Community 35
- Community 36
- Community 37
- Community 38
- Community 39
- Community 40
- Community 41
- Community 42
- Community 43
- Community 44
- Community 45
- Community 46
- Community 47
- Community 48
- Community 49
- Community 50
- Community 51
- Community 52
- Community 53
- Community 54
- Community 55
- Community 56
- Community 57
- Community 58
- Community 59
- Community 60
- Community 61
- Community 62
- Community 63
- Community 64
- Community 65
- Community 66
- Community 67
- Community 68
- Community 69
- Community 70
- Community 71
- Community 72
- Community 73
- Community 74
- Community 75
- Community 76
- Community 77
- Community 78
- Community 79
- Community 80
- Community 81
- Community 82
- Community 83
- Community 90

## God Nodes (most connected - your core abstractions)
1. `TradeSignal` - 65 edges
2. `MarketDataService` - 60 edges
3. `PaperTradingService` - 50 edges
4. `StockRepository` - 46 edges
5. `Settings` - 42 edges
6. `TradingAgent` - 40 edges
7. `AutoTrader` - 38 edges
8. `YahooFinanceProvider` - 35 edges
9. `ResearchAgent` - 34 edges
10. `HistoricalPriceRepository` - 34 edges

## Surprising Connections (you probably didn't know these)
- `test_market_history_timeframe_uses_timeframe_map()` --indirect_call--> `get_market_data_service()`  [INFERRED]
  tests/test_system_and_fixes.py → app/api/dependencies.py
- `test_fundamental_checklist_scores_present_metrics_and_lists_missing_ones()` --calls--> `analyze_fundamentals()`  [EXTRACTED]
  tests/test_agents_insights.py → app/agents/fundamental/agent.py
- `test_news_lexicon_classifies_positive_and_negative_headlines()` --calls--> `analyze_headlines()`  [EXTRACTED]
  tests/test_agents_insights.py → app/agents/news/sentiment.py
- `test_news_neutral_and_empty_inputs_are_explicit()` --calls--> `analyze_headlines()`  [EXTRACTED]
  tests/test_agents_insights.py → app/agents/news/sentiment.py
- `agent_overrides()` --indirect_call--> `get_research_agent()`  [INFERRED]
  tests/test_agents_api.py → app/api/dependencies.py

## Import Cycles
- None detected.

## Communities (92 total, 20 thin omitted)

### Community 0 - "React Frontend"
Cohesion: 0.05
Nodes (94): React Frontend, Alerts, Analysis, App(), AutoTrading, Backtests, Dashboard, Portfolios (+86 more)

### Community 1 - "Strategies & Indicators"
Cohesion: 0.07
Nodes (25): calculate_indicators(), _latest(), Strategy, StrategyResult, TradeSignal, BollingerBandsStrategy, MACDMomentum, MovingAverageCrossover (+17 more)

### Community 2 - "Auto-Trading API"
Cohesion: 0.06
Nodes (32): get_auto_trader(), persist_auto_trader_config(), auto_trading_configure(), auto_trading_decisions(), auto_trading_disable(), auto_trading_enable(), auto_trading_kill_switch(), auto_trading_run_cycle() (+24 more)

### Community 3 - "Backtesting Engine"
Cohesion: 0.07
Nodes (34): calculate_indicator_series(), get_market_data_service(), backtest_ticker(), optimize_ticker(), _parse_int_list(), BacktestResponse, BacktestTradeResponse, EquityPointResponse (+26 more)

### Community 4 - "Portfolio Allocation"
Cohesion: 0.07
Nodes (31): create_portfolio(), _execute_plan(), portfolio_correlations(), portfolio_risk_parity(), _position_tickers(), rebalance_portfolio(), _selected_tickers(), _target_weights() (+23 more)

### Community 5 - "Research Agent"
Cohesion: 0.08
Nodes (17): build_research_report(), ResearchNarrator, TradingAgent, get_paper_orders(), get_paper_portfolio(), list_portfolios(), HistoricalPriceRepository, run_pipeline() (+9 more)

### Community 6 - "Market Data API"
Cohesion: 0.07
Nodes (26): get_telegram_notifier(), get_trading_agent(), _money(), telegram_send_report(), telegram_test(), TelegramSendReportRequest, TelegramSendReportResponse, TelegramTestRequest (+18 more)

### Community 8 - "Alerts Service"
Cohesion: 0.06
Nodes (9): Base, upgrade(), upgrade(), upgrade(), upgrade(), create_demo_session(), db_session(), ohlcv_frame() (+1 more)

### Community 9 - "Symbol Catalog"
Cohesion: 0.06
Nodes (22): api_config_form(), date_range_form(), export_form(), indicator_overlay_form(), period_interval_selector(), position_size_form(), research_run_form(), ticker_search_form() (+14 more)

### Community 10 - "Database"
Cohesion: 0.11
Nodes (6): PaperOrder, PaperPortfolio, PaperPosition, PaperTradingService, PaperOrderRepository, PaperPortfolioRepository

### Community 11 - "Signal Agents"
Cohesion: 0.07
Nodes (35): dependencies, clsx@^2.1.1, lucide-react@^0.454.0, react@^18.3.1, react-dom@^18.3.1, tailwind-merge@^2.5.2, devDependencies, autoprefixer@^10.4.20 (+27 more)

### Community 12 - "Execution Engine"
Cohesion: 0.12
Nodes (16): render_live_position_feed(), execute_trade(), main(), monitor_positions(), calculate_position_size(), main(), _run_with_client(), run_async() (+8 more)

### Community 13 - "Scheduler"
Cohesion: 0.08
Nodes (10): list_symbols(), sync_symbols(), SymbolItem, SymbolListResponse, SymbolSyncResponse, catalog_size(), seed_symbol_catalog(), test_seed_symbol_catalog_is_idempotent() (+2 more)

### Community 14 - "Deep Research"
Cohesion: 0.10
Nodes (7): BrokerFill, BrokerInterface, PaperBroker, RiskLimits, PositionSizer, RiskRejected, RiskValidator

### Community 15 - "Frontend Tests"
Cohesion: 0.12
Nodes (14): create_backtest_equity_chart(), create_backtest_price_chart(), create_candlestick_chart(), create_equity_curve(), create_indicator_chart(), create_pnl_chart(), main(), main() (+6 more)

### Community 16 - "Backend Tests"
Cohesion: 0.10
Nodes (9): FundamentalAnalysisAgent, AnalysisSignalRepository, AnalysisSignal, fundamentals(), test_analyze_persists_to_database(), test_missing_data_returns_hold_with_low_confidence(), test_neutral_fundamentals_yield_hold(), test_strong_fundamentals_yield_buy() (+1 more)

### Community 17 - "GitHub Actions CI"
Cohesion: 0.10
Nodes (12): main(), show_quick_stats(), test_connection(), FrontendSettings, get_frontend_settings(), _cached_result(), display_insight_tabs(), display_research_report() (+4 more)

### Community 18 - "Streamlit Legacy"
Cohesion: 0.11
Nodes (12): analyze_headlines(), HeadlineAnalysis, _json(), NewsLLMOutput, NewsProvider, NewsSentimentAgent, NewsSentimentReport, YahooNewsProvider (+4 more)

### Community 19 - "Docker Compose"
Cohesion: 0.13
Nodes (9): ResearchAgent, get_debate_agent(), get_fundamental_agent(), get_rationale_agent(), get_research_agent(), run_research(), deep_research(), DeepResearchResponse (+1 more)

### Community 20 - "Kubernetes"
Cohesion: 0.13
Nodes (5): AlertService, acknowledge_alert(), list_alerts(), AlertResponse, Alert

### Community 21 - "Cloud Deployment"
Cohesion: 0.10
Nodes (3): get_settings(), Settings, _settings()

### Community 22 - "Readme Docs"
Cohesion: 0.12
Nodes (5): _headline_from_item(), MarketDataProvider, ProviderEmptyResponse, ProviderError, ProviderRateLimitError

### Community 23 - "Plan Roadmap"
Cohesion: 0.11
Nodes (9): get_async_engine(), get_async_session(), get_db(), get_engine(), get_session_factory(), test_analysis_signals_endpoint_returns_list(), test_auto_trading_persists_decisions_across_requests(), test_market_history_timeframe_uses_timeframe_map() (+1 more)

### Community 24 - "Actions Demo"
Cohesion: 0.16
Nodes (7): ProviderInvalidTicker, ProviderNetworkError, YahooFinanceProvider, test_yahoo_provider_maps_empty_and_network_errors(), test_yahoo_provider_passes_ticker_period_interval_and_normalizes(), test_yahoo_provider_rejects_unsupported_interval(), test_yahoo_provider_returns_available_company_information()

### Community 25 - "Requirements"
Cohesion: 0.16
Nodes (9): analyze_ticker(), list_recent_signals(), scan_watchlist(), AnalysisEnsembleResponse, AnalysisResponse, AnalysisScanItem, AnalysisScanRequest, AnalysisScanResponse (+1 more)

### Community 26 - "Community 26"
Cohesion: 0.21
Nodes (4): _bars_for(), MarketDataService, test_service_persists_and_updates_duplicate_bars(), test_service_uses_provider_latest_and_persists_it()

### Community 27 - "Community 27"
Cohesion: 0.15
Nodes (6): _parse_tickers(), lifespan(), ScheduledResearchRunner, test_market_stream_ticker_parser_normalizes_and_limits(), test_scheduled_research_is_opt_in(), test_scheduled_research_ticker_configuration_is_normalized()

### Community 28 - "Community 28"
Cohesion: 0.13
Nodes (3): Stock, StockRepository, seed_demo_data()

### Community 29 - "Community 29"
Cohesion: 0.18
Nodes (10): get_latest_market_data(), get_market_data(), get_market_history(), health(), _raise_market_data_error(), _timeframe_to_dates(), HealthResponse, MarketBar (+2 more)

### Community 30 - "Community 30"
Cohesion: 0.10
Nodes (20): Alembic Migrations, Alerts, Auto-Trading Engine, Cloud Managed Services, Docker Compose, Explainability Agents, FastAPI Backend, Kubernetes (+12 more)

### Community 31 - "Community 31"
Cohesion: 0.18
Nodes (8): deterministic_rationale(), _dump(), RationaleAgent, RationaleLLMOutput, TradeRationale, report_facts(), trade_rationale(), test_rationale_preserves_the_deterministic_signal()

### Community 32 - "Community 32"
Cohesion: 0.14
Nodes (3): extract_json_object(), parse_structured(), test_structured_json_parsing_tolerates_fences_but_rejects_invalid_shapes()

### Community 33 - "Community 33"
Cohesion: 0.17
Nodes (7): MacroRegimeAgent, risk_off(), risk_on(), test_missing_indicators_returns_hold_low_confidence(), test_neutral_regime_yields_hold(), test_risk_off_regime_yields_sell(), test_risk_on_regime_yields_buy()

### Community 34 - "Community 34"
Cohesion: 0.20
Nodes (6): MLDirectionAgent, _down_trend_bars(), test_down_trend_ml_predicts_sell_or_hold(), test_insufficient_bars_returns_hold_low_confidence(), test_up_trend_ml_predicts_buy(), _up_trend_bars()

### Community 35 - "Community 35"
Cohesion: 0.10
Nodes (19): compilerOptions, allowImportingTsExtensions, baseUrl, isolatedModules, jsx, lib, module, moduleResolution (+11 more)

### Community 36 - "Community 36"
Cohesion: 0.18
Nodes (6): analyze_fundamentals(), FundamentalAnalysisAgent, FundamentalReport, FundamentalsProvider, _number(), fundamental_analysis()

### Community 37 - "Community 37"
Cohesion: 0.20
Nodes (9): ResearchReport, PaperOrderResponse, PaperPortfolioResponse, PositionSummary, ProtectiveMonitorResponse, TradeExecutionRequest, monitor_paper_positions(), run_trading_agent() (+1 more)

### Community 38 - "Community 38"
Cohesion: 0.21
Nodes (10): _authorized(), market_data_stream(), _market_snapshot_sync(), _parse_bool(), _parse_interval(), _position_snapshot_sync(), position_stream(), _push_loop() (+2 more)

### Community 39 - "Community 39"
Cohesion: 0.22
Nodes (9): build_debate(), DebateAgent, DebateArgument, DebateLLMOutput, DebateResult, _json(), _ratio(), multi_agent_debate() (+1 more)

### Community 40 - "Community 40"
Cohesion: 0.17
Nodes (6): DataQualityIssue, validate_and_normalize(), ValidationResult, test_validation_normalizes_names_and_timezone_without_changing_prices(), test_validation_rejects_invalid_rows_and_reports_duplicate_timestamps(), test_validation_reports_missing_columns()

### Community 41 - "Community 41"
Cohesion: 0.21
Nodes (6): EnsembleAnalyzer, _signals(), test_ensemble_buy_when_majority_buy(), test_ensemble_empty_returns_hold(), test_ensemble_hold_when_split(), test_ensemble_sell_when_majority_sell()

### Community 42 - "Community 42"
Cohesion: 0.24
Nodes (5): OrderFlowAgent, _bars(), test_insufficient_bars_returns_hold(), test_price_above_vwap_high_volume_yields_buy(), test_price_below_vwap_high_volume_yields_sell_or_hold()

### Community 43 - "Community 43"
Cohesion: 0.23
Nodes (7): SentimentAnalysisAgent, provider(), test_analyze_persists_to_database(), test_mixed_headlines_yield_hold(), test_negative_headlines_yield_sell(), test_no_headlines_returns_hold_low_confidence(), test_positive_headlines_yield_buy()

### Community 45 - "Community 45"
Cohesion: 0.26
Nodes (9): HistoricalPrice, add_stock_and_bar(), buy(), service(), test_buy_without_stop_loss_is_persistently_rejected(), test_daily_loss_limit_blocks_new_buys_but_keeps_audit(), test_paper_buy_sizes_position_and_replays_idempotently(), test_paper_sell_closes_position_and_records_realized_pnl() (+1 more)

### Community 46 - "Community 46"
Cohesion: 0.14
Nodes (9): FakeFundamentalsProvider, FakeNewsProvider, make_bars(), make_report(), SampleSchema, test_fundamental_agent_delegates_to_the_provider(), test_fundamental_checklist_scores_present_metrics_and_lists_missing_ones(), test_news_lexicon_classifies_positive_and_negative_headlines() (+1 more)

### Community 47 - "Community 47"
Cohesion: 0.13
Nodes (5): record_market_data_fetch(), record_order(), record_research_run(), record_strategy_vote(), update_trading_metrics()

### Community 48 - "Community 48"
Cohesion: 0.19
Nodes (4): health_check(), liveness_check(), readiness_check(), system_status()

### Community 49 - "Community 49"
Cohesion: 0.23
Nodes (14): steps, steps, lint-and-type-check, test-sqlite, name, runs-on, steps, steps (+6 more)

### Community 50 - "Community 50"
Cohesion: 0.16
Nodes (5): test_research_agent_errors_use_market_data_status_codes(), sample_bar(), test_api_maps_errors_to_meaningful_status_codes(), test_fetch_endpoint_returns_a_validated_response(), test_latest_and_history_endpoints_return_expected_shapes()

### Community 51 - "Community 51"
Cohesion: 0.15
Nodes (13): with, cache, context, file, format, load, output, push (+5 more)

### Community 53 - "Community 53"
Cohesion: 0.22
Nodes (3): MarketDataServiceError, MarketDataServiceStockNotFound, MarketDataServiceValidationError

### Community 56 - "Community 56"
Cohesion: 0.18
Nodes (10): compilerOptions, allowImportingTsExtensions, isolatedModules, module, moduleResolution, noEmit, resolveJsonModule, target (+2 more)

### Community 58 - "Community 58"
Cohesion: 0.29
Nodes (4): main(), cached_market_data(), cached_symbols(), invalidate_market_data()

### Community 59 - "Community 59"
Cohesion: 0.20
Nodes (10): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, container_name, environment, image, networks, ports (+2 more)

### Community 60 - "Community 60"
Cohesion: 0.33
Nodes (5): _market_html(), _positions_html(), render_live_market_feed(), _template(), _websocket_url()

### Community 61 - "Community 61"
Cohesion: 0.20
Nodes (9): name, needs, runs-on, jobs, docker-build, security-scan, name, name (+1 more)

### Community 62 - "Community 62"
Cohesion: 0.39
Nodes (6): get_analysis_service(), _clear(), _override_service(), test_analyze_ticker_returns_ensemble(), test_scan_rejects_empty_watchlist(), test_scan_watchlist_ranked()

### Community 64 - "Community 64"
Cohesion: 0.22
Nodes (8): command, environment, volumes, APP_ENV, volumes, services, api, migrate

### Community 65 - "Community 65"
Cohesion: 0.22
Nodes (9): command, container_name, depends_on, networks, ports, volumes, postgres, condition (+1 more)

### Community 66 - "Community 66"
Cohesion: 0.22
Nodes (9): env, DATABASE_URL, PYTHON_VERSION, test-postgres, env, name, runs-on, services (+1 more)

### Community 68 - "Community 68"
Cohesion: 0.25
Nodes (7): networks, trademind-network, services, driver, version, volumes, postgres_data

### Community 69 - "Community 69"
Cohesion: 0.25
Nodes (8): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, env, image, options, ports, postgres

### Community 70 - "Community 70"
Cohesion: 0.36
Nodes (5): service(), test_alert_severity_is_validated(), test_alerts_api_lists_and_acknowledges(), test_create_list_filter_and_acknowledge_alerts(), test_webhook_failure_cannot_block_alert_persistence()

### Community 71 - "Community 71"
Cohesion: 0.50
Nodes (6): add_stock_and_bar(), buy(), make_service(), test_create_portfolio_validates_names_and_starting_cash(), test_named_portfolios_keep_cash_positions_and_orders_separate(), test_protective_monitoring_only_touches_the_selected_portfolio()

### Community 73 - "Community 73"
Cohesion: 0.29
Nodes (7): streamlit, command, container_name, depends_on, networks, ports, volumes

### Community 75 - "Community 75"
Cohesion: 0.33
Nodes (5): environment, restart, APP_ENV, services, api

### Community 76 - "Community 76"
Cohesion: 0.33
Nodes (6): environment, if, name, needs, runs-on, deploy-staging

### Community 78 - "Community 78"
Cohesion: 0.40
Nodes (5): interval, retries, test, timeout, healthcheck

### Community 80 - "Community 80"
Cohesion: 0.40
Nodes (5): on, pull_request, push, branches, branches

### Community 81 - "Community 81"
Cohesion: 0.67
Nodes (4): build, context, dockerfile, build

### Community 82 - "Community 82"
Cohesion: 0.50
Nodes (4): environment, DATABASE_URL, ENVIRONMENT, LOG_LEVEL

### Community 83 - "Community 83"
Cohesion: 0.50
Nodes (4): FASTAPI_BASE_URL, STREAMLIT_SERVER_ADDRESS, STREAMLIT_SERVER_PORT, environment

## Knowledge Gaps
- **19 isolated node(s):** `PostgreSQL Database`, `Streamlit Dashboard`, `Yahoo Finance`, `Six Deterministic Strategies`, `Backtester` (+14 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 699 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **20 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `APIClient` connect `Notifications` to `GitHub Actions CI`, `Execution Engine`?**
  _High betweenness centrality (0.045) - this node is a cross-community bridge._
- **Are the 37 inferred relationships involving `TradeSignal` (e.g. with `build_debate()` and `DebateResult`) actually correct?**
  _`TradeSignal` has 37 INFERRED edges - model-reasoned connections that need verification._
- **What connects `PostgreSQL Database`, `Streamlit Dashboard`, `Yahoo Finance` to the rest of the system?**
  _19 weakly-connected nodes found - possible missing edges._
- **Should `React Frontend` be split into smaller, more focused modules?**
  _Cohesion score 0.05424496867919499 - nodes in this community are weakly interconnected._
- **Why does `MarketDataService` connect `Community 26` to `Strategies & Indicators`, `Backtesting Engine`, `Portfolio Allocation`, `Research Agent`, `Market Data API`, `Community 38`, `Alerts Service`, `Community 41`, `Community 40`, `Community 44`, `Community 45`, `Docker Compose`, `Community 53`, `Readme Docs`, `Actions Demo`, `Community 27`, `Community 28`, `Community 29`?**
  _High betweenness centrality (0.041) - this node is a cross-community bridge._
- **Are the 22 inferred relationships involving `MarketDataService` (e.g. with `ResearchAgent` and `TradingAgent`) actually correct?**
  _`MarketDataService` has 22 INFERRED edges - model-reasoned connections that need verification._
- **Should `Strategies & Indicators` be split into smaller, more focused modules?**
  _Cohesion score 0.0694579681921454 - nodes in this community are weakly interconnected._