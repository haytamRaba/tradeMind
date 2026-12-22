export type Signal = "BUY" | "HOLD" | "SELL" | "INSUFFICIENT_DATA";
export type MarketStreamState = "connecting" | "live" | "reconnecting";

export type Page =
  | "dashboard"
  | "watchlist"
  | "analysis"
  | "learning"
  | "casablanca-market"
  | "demo"
  | "portfolios"
  | "backtests"
  | "auto-trading"
  | "alerts"
  | "telegram"
  | "settings";

export interface SymbolItem {
  symbol: string;
  name: string;
  exchange: string;
  sector: string;
}

export interface MarketBar {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  source?: string;
}

export interface SymbolsResponse {
  count: number;
  symbols: SymbolItem[];
  source: string;
}

export interface SymbolSyncResponse {
  inserted: number;
  total: number;
  catalog_size: number;
}

export interface EnsembleSignal {
  ticker: string;
  signal: Signal;
  confidence: number;
  score: number;
  method_votes: Record<string, { signal: string; confidence: number; weight: number }>;
}

export interface AnalysisSignalItem {
  ticker: string;
  method: string;
  signal: Signal;
  confidence: number;
  details: Record<string, unknown>;
}

export interface AnalysisResponse {
  ticker: string;
  ensemble: EnsembleSignal;
  signals: AnalysisSignalItem[];
}

export interface ScanItem {
  ticker: string;
  signal: Signal;
  confidence: number;
  score: number;
}

export interface DeepResearchResponse {
  report: {
    ticker: string;
    generated_at: string;
    latest_price: number;
    observations: number;
    indicators: Record<string, number | null>;
    signal: Signal;
    proposed_stop_loss: number | null;
    proposed_take_profit: number | null;
    interpretation: string;
    interpretation_source: string;
    limitations: string[];
    decision: {
      signal: Signal;
      buy_votes: number;
      sell_votes: number;
      hold_votes: number;
      strategies: Array<{
        strategy: string;
        signal: string;
        evidence: string;
      }>;
    };
  };
  rationale: {
    ticker: string;
    signal: Signal;
    confidence: number;
    thesis: string;
    key_factors: string[];
    risks: string[];
    invalidation_conditions: string[];
    source: string;
  };
  debate: {
    signal: Signal;
    confidence: number;
    judge_summary: string;
    risk_flags: string[];
    bull_case: { agent: string; stance: string; arguments: string[] };
    bear_case: { agent: string; stance: string; arguments: string[] };
    risk_case: { agent: string; stance: string; arguments: string[] };
  };
  news_sentiment: {
    ticker: string;
    signal: string;
    confidence: number;
    analyzed: number;
    positive: number;
    negative: number;
    neutral: number;
    mean_score: number;
    summary: string;
    headlines: Array<{ headline: string; label: string; score: number }>;
  } | null;
  fundamentals: {
    ticker: string;
    name: string;
    sector?: string | null;
    rating: string;
    score: number;
    strengths: string[];
    weaknesses: string[];
    missing_metrics: string[];
    limitations: string[];
    metrics: Record<string, unknown>;
  } | null;
  errors: Array<{ section: string; message: string }>;
}

export interface PreTradeReview {
  ticker: string;
  signal: Signal;
  summary: string;
  considerations: string[];
  parameters: {
    horizon: "short" | "medium" | "long";
    risk_profile: "conservative" | "balanced" | "aggressive";
    objective: "growth" | "income" | "capital_preservation";
    focus: "technical" | "fundamental" | "news" | "risk" | "all";
    question: string;
  };
  evidence: Array<{ source: string; category: string; content: string }>;
  generated_at: string;
  source: "retrieval" | "openai";
}

export interface DemoPolicy {
  starting_balance_mad: number;
  risk_per_trade_pct: number;
  max_position_pct: number;
  max_portfolio_exposure_pct: number;
  max_daily_loss_pct: number;
  max_open_positions: number;
  max_trades_per_day: number;
  cooldown_minutes: number;
  max_holding_days: number;
  research_period: "1mo" | "3mo" | "6mo" | "1y";
}

export interface DemoAccount {
  account_id: string;
  portfolio: string;
  currency: "MAD";
  starting_balance: number;
  cash: number;
  equity: number;
  market_exposure: number;
  realized_pnl_today: number;
  positions: Position[];
  usd_mad_rate: number | null;
}

export interface DemoAgentResult {
  account_id: string;
  ticker: string;
  mode: "teacher" | "automatic";
  signal: Signal;
  price_usd: number;
  price_mad: number;
  usd_mad_rate: number;
  quote_currency?: string;
  quote_to_mad_rate?: number;
  rationale: string;
  analysis: DeepResearchResponse["report"];
  review: PreTradeReview;
  execution: PaperOrder | null;
}

export interface DemoMonitorResult {
  account_id: string;
  checked: string[];
  errors: Array<{ ticker: string; message: string }>;
  exits: Array<{
    ticker: string;
    reason: "stop_loss" | "take_profit" | "max_holding_time";
    held_days: number;
    order: PaperOrder;
  }>;
}

export interface AutoTraderStatus {
  enabled: boolean;
  kill_switch: boolean;
  dry_run: boolean;
  watchlist: string[];
  daily_trade_count: number;
  max_daily_trades: number;
  cooldown_minutes?: number;
  max_positions: number;
}

export interface AutoTraderDecision {
  ticker: string;
  action: string;
  confidence: number;
  reason: string;
  signal: Signal;
  score: number;
  dry_run: boolean;
  executed: boolean;
  order_id: number | null;
}

export interface AutoTraderConfig {
  watchlist: string[];
  dry_run: boolean;
  kill_switch: boolean;
  max_daily_trades: number;
  cooldown_minutes: number;
  max_positions: number;
}

export interface Position {
  ticker: string;
  quantity: number;
  average_entry_price: number;
  latest_price: number;
  market_value: number;
  unrealized_pnl: number;
  stop_loss: number;
  take_profit: number | null;
}

export interface Portfolio {
  name: string;
  starting_cash?: number;
  cash: number;
  equity: number;
  market_exposure: number;
  unrealized_pnl: number;
  realized_pnl_today: number;
  positions: Position[];
}

export interface PortfolioSummary {
  name: string;
  starting_cash: number;
  cash: number;
  equity: number;
  market_exposure: number;
  positions: number;
}

export interface PaperOrder {
  order_id: number | null;
  ticker: string;
  side: string;
  status: "FILLED" | "REJECTED" | "SKIPPED";
  quantity: number;
  execution_price: number;
  stop_loss: number | null;
  take_profit: number | null;
  realized_pnl: number;
  fee?: number;
  cash_after: number | null;
  idempotency_key: string;
  message: string;
  replayed: boolean;
}

export interface PaperPerformance {
  portfolio: string;
  currency: string;
  starting_cash: number;
  equity: number;
  total_return_pct: number;
  unrealized_pnl: number;
  realized_pnl: number;
  fees: number;
  filled_orders: number;
  rejected_orders: number;
  closed_sales: number;
  winning_sales: number;
  losing_sales: number;
  win_rate_pct: number | null;
  profit_factor: number | null;
  realized_max_drawdown_pct: number;
  realized_curve: Array<{ timestamp: string; equity: number }>;
  valuation_warnings: string[];
}

export interface RebalanceResponse {
  portfolio: string;
  method: string;
  equity: number;
  weights: Record<string, number>;
  plan: Array<{
    ticker: string;
    side: "BUY" | "SELL";
    quantity: number;
    current_value?: number;
    target_value?: number;
    estimated_price?: number;
  }>;
  executed: Array<Record<string, unknown>>;
}

export interface BacktestResponse {
  ticker: string;
  period: string;
  interval: string;
  strategy: string;
  initial_cash: number;
  final_equity: number;
  total_return_pct: number;
  annualized_return_pct: number;
  buy_and_hold_return_pct: number;
  max_drawdown_pct: number;
  sharpe_ratio: number | null;
  win_rate_pct: number;
  profit_factor: number | null;
  total_trades: number;
  wins: number;
  losses: number;
  average_trade_return_pct: number;
  exposure_pct: number;
  trades: Array<{
    entry_time: string;
    exit_time: string;
    entry_price: number;
    exit_price: number;
    quantity: number;
    pnl: number;
    return_pct: number;
    exit_reason: string;
  }>;
  equity_curve: Array<{
    timestamp: string;
    equity: number;
    cash: number;
    position_value: number;
    drawdown_pct: number;
  }>;
}

export interface OptimizationResponse {
  ticker: string;
  method: string;
  evaluated: number;
  best: {
    parameters: Record<string, unknown>;
    total_return_pct: number;
    annualized_return_pct: number;
    max_drawdown_pct: number;
    sharpe_ratio: number | null;
    win_rate_pct: number;
    profit_factor: number | null;
    total_trades: number;
  } | null;
  results: Array<{
    parameters: Record<string, unknown>;
    total_return_pct: number;
    annualized_return_pct: number;
    max_drawdown_pct: number;
    sharpe_ratio: number | null;
    win_rate_pct: number;
    profit_factor: number | null;
    total_trades: number;
  }>;
}

export interface AlertItem {
  id: number;
  severity: "INFO" | "WARNING" | "CRITICAL";
  category: string;
  message: string;
  ticker: string | null;
  payload: unknown;
  acknowledged: boolean;
  created_at: string | null;
}

export interface SystemStatus {
  status: string;
  database: string;
  auth_required: boolean;
  telegram_configured: boolean;
  openai_configured: boolean;
  scheduled_research_enabled: boolean;
  scheduled_research_tickers: string[];
  scheduled_research_interval_minutes: number;
  paper_initial_cash: number;
  risk_limits: {
    max_risk_per_trade_pct: number;
    max_position_pct: number;
    max_portfolio_exposure_pct: number;
    max_daily_loss_pct: number;
    max_open_positions: number;
    max_correlation: number;
  };
}
