import type {
  AlertItem,
  AnalysisResponse,
  AutoTraderConfig,
  AutoTraderDecision,
  AutoTraderStatus,
  BacktestResponse,
  DeepResearchResponse,
  DemoAccount,
  DemoAgentResult,
  DemoMonitorResult,
  DemoPolicy,
  PreTradeReview,
  MarketBar,
  OptimizationResponse,
  PaperOrder,
  PaperPerformance,
  Portfolio,
  PortfolioSummary,
  RebalanceResponse,
  ScanItem,
  SymbolSyncResponse,
  SymbolsResponse,
  SystemStatus,
  MarketStreamState,
} from "@/types";
import {
  getCachedHistory,
  mergeLiveMarketBar,
  setCachedHistory,
  type MarketHistory,
} from "@/services/historyCache";

const BASE = import.meta.env.VITE_API_BASE_URL ?? "";

let apiKey: string | undefined;
let modelApiKey: string | undefined;

export function setApiKey(key: string) {
  apiKey = key.trim() || undefined;
}

export function getApiKey(): string | undefined {
  return apiKey;
}

export function setModelApiKey(key: string) {
  modelApiKey = key.trim() || undefined;
}

function buildHeaders(extra?: HeadersInit): HeadersInit {
  const h: Record<string, string> = { "Content-Type": "application/json" };
  if (apiKey) h["X-API-Key"] = apiKey;
  if (modelApiKey) h["X-Model-API-Key"] = modelApiKey;
  if (extra) {
    Object.assign(h, extra);
  }
  return h;
}

function parseErrorMessage(raw: string, status: number): string {
  if (!raw) return `Request failed (${status})`;
  try {
    const parsed = JSON.parse(raw);
    if (typeof parsed.detail === "string") return parsed.detail;
    if (parsed.detail?.message) return parsed.detail.message;
    if (Array.isArray(parsed.detail)) {
      return parsed.detail.map((d: { msg?: string }) => d.msg).filter(Boolean).join(", ");
    }
  } catch {
    // Plain text fallback
  }
  return raw;
}

async function request<T>(
  input: string,
  init?: RequestInit,
  signal?: AbortSignal
): Promise<T> {
  const res = await fetch(`${BASE}${input}`, {
    ...init,
    headers: buildHeaders(init?.headers),
    ...(signal ? { signal } : {}),
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => "");
    throw new Error(parseErrorMessage(detail, res.status));
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export function wsUrl(path: string, params: Record<string, string | number | boolean>): string {
  const origin = BASE
    ? BASE.replace(/^http/i, "ws")
    : `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}`;
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => sp.set(k, String(v)));
  if (apiKey) sp.set("api_key", apiKey);
  return `${origin}${path}?${sp.toString()}`;
}

function subscribeMarketData(
  ticker: string,
  onBar: (bar: MarketBar) => void,
  onState: (state: MarketStreamState) => void,
  intervalSeconds = 15
): () => void {
  let stopped = false;
  let socket: WebSocket | undefined;
  let reconnectTimer: number | undefined;
  let reconnectDelay = 1_000;

  const connect = () => {
    if (stopped) return;
    onState(reconnectDelay === 1_000 ? "connecting" : "reconnecting");
    try {
      socket = new WebSocket(
        wsUrl("/ws/market-data", {
          tickers: ticker,
          interval_seconds: intervalSeconds,
        })
      );
      socket.addEventListener("open", () => {
        reconnectDelay = 1_000;
        onState("live");
      });
      socket.addEventListener("message", (event) => {
        try {
          const payload = JSON.parse(String(event.data)) as {
            type?: string;
            bars?: Array<MarketBar & { ticker?: string; error?: string }>;
          };
          if (payload.type !== "market_data" || !Array.isArray(payload.bars)) return;
          for (const row of payload.bars) {
            if (
              row.ticker?.toUpperCase() !== ticker.toUpperCase() ||
              row.error ||
              !row.timestamp ||
              !Number.isFinite(Date.parse(row.timestamp)) ||
              ![row.open, row.high, row.low, row.close, row.volume].every((value) =>
                Number.isFinite(Number(value))
              )
            ) {
              continue;
            }
            const bar: MarketBar = {
              timestamp: row.timestamp,
              open: Number(row.open),
              high: Number(row.high),
              low: Number(row.low),
              close: Number(row.close),
              volume: Number(row.volume),
            };
            mergeLiveMarketBar(ticker, bar);
            onBar(bar);
          }
        } catch {
          // Ignore malformed messages and keep the stream connected.
        }
      });
      socket.addEventListener("close", () => {
        if (stopped) return;
        onState("reconnecting");
        reconnectTimer = window.setTimeout(connect, reconnectDelay);
        reconnectDelay = Math.min(reconnectDelay * 2, 30_000);
      });
      socket.addEventListener("error", () => socket?.close());
    } catch {
      onState("reconnecting");
      reconnectTimer = window.setTimeout(connect, reconnectDelay);
      reconnectDelay = Math.min(reconnectDelay * 2, 30_000);
    }
  };

  connect();
  return () => {
    stopped = true;
    if (reconnectTimer !== undefined) window.clearTimeout(reconnectTimer);
    socket?.close();
  };
}

export const api = {
  moroccoMarket: (signal?: AbortSignal) =>
    request<import("@/components/MoroccoMarketView").MoroccoMarket>("/api/v1/morocco/market", undefined, signal),
  moroccoNews: (category: "overview" | "economics", signal?: AbortSignal) =>
    request<import("@/components/MoroccoMarketView").MoroccoNews>(`/api/v1/morocco/news/${category}`, undefined, signal),
  // Health & system
  healthReady: (signal?: AbortSignal) =>
    request<{ status: string; database: string; auth_required?: boolean }>("/health/ready", undefined, signal),
  systemStatus: (signal?: AbortSignal) =>
    request<SystemStatus>("/api/v1/system/status", undefined, signal),

  // Market data & symbols
  history: (
    ticker: string,
    options?: { timeframe?: string; start?: string; end?: string },
    signal?: AbortSignal
  ) => {
    const cached = getCachedHistory(ticker, options);
    if (cached && !signal?.aborted) return Promise.resolve(cached);

    const params = new URLSearchParams();
    if (options?.timeframe) params.set("timeframe", options.timeframe);
    if (options?.start) params.set("start", options.start);
    if (options?.end) params.set("end", options.end);
    const query = params.toString();
    return request<MarketHistory>(
      "/api/v1/market-data/" +
        encodeURIComponent(ticker) +
        "/history" +
        (query ? "?" + query : ""),
      undefined,
      signal
    ).then((history) => {
      setCachedHistory(ticker, options, history);
      return history;
    });
  },
  subscribeMarketData,
  symbols: (q?: string, limit = 100, signal?: AbortSignal) =>
    request<SymbolsResponse>(
      `/api/v1/symbols?q=${encodeURIComponent(q ?? "")}&limit=${limit}`,
      undefined,
      signal
    ),
  syncSymbols: () => request<SymbolSyncResponse>("/api/v1/symbols/sync", { method: "POST" }),

  // Analysis & deep research
  analysis: (ticker: string, signal?: AbortSignal) =>
    request<AnalysisResponse>(`/api/v1/analysis/${encodeURIComponent(ticker)}`, undefined, signal),
  scan: (watchlist: string, signal?: AbortSignal) =>
    request<{ results: ScanItem[] }>(
      `/api/v1/analysis/scan?watchlist=${encodeURIComponent(watchlist)}`,
      undefined,
      signal
    ),
  deepResearch: (
    ticker: string,
    options: { period?: string; includeNews?: boolean; includeFundamentals?: boolean } = {},
    signal?: AbortSignal
  ) => {
    const params = new URLSearchParams({
      period: options.period ?? "6mo",
      interval: "1d",
      include_news: String(options.includeNews ?? true),
      include_fundamentals: String(options.includeFundamentals ?? true),
    });
    return request<DeepResearchResponse>(
      `/api/v1/agents/deep-research/${encodeURIComponent(ticker)}?${params.toString()}`,
      undefined,
      signal
    );
  },
  preTradeReview: (
    ticker: string,
    params: PreTradeReview["parameters"],
    signal?: AbortSignal
  ) =>
    request<PreTradeReview>(`/api/v1/agents/pre-trade/${encodeURIComponent(ticker)}`, {
      method: "POST",
      body: JSON.stringify(params),
      signal,
    }),
  executeTrade: (ticker: string, portfolio = "default") =>
    request<{ research: DeepResearchResponse["report"]; execution: PaperOrder }>(
      `/api/v1/agents/trading/${encodeURIComponent(ticker)}/execute?portfolio=${encodeURIComponent(portfolio)}`,
      {
        method: "POST",
        body: JSON.stringify({
          idempotency_key: `ui-${portfolio}-${ticker}-${Date.now()}`.slice(0, 64),
        }),
      }
    ),
  initializeDemo: (accountId: string, policy: DemoPolicy) =>
    request<DemoAccount>(`/api/v1/demo/accounts/${encodeURIComponent(accountId)}/initialize`, {
      method: "POST",
      body: JSON.stringify({ policy }),
    }),
  demoAccount: (accountId: string, signal?: AbortSignal) =>
    request<DemoAccount>(`/api/v1/demo/accounts/${encodeURIComponent(accountId)}`, undefined, signal),
  processDemoRequest: (
    accountId: string,
    payload: {
      ticker: string;
      request: string;
      request_id: string;
      mode: "teacher" | "automatic";
      active: boolean;
      validated: boolean;
      policy: DemoPolicy;
      strategy_profile?: "consensus" | "trend" | "reversion";
      agent_role?: "research" | "teacher" | "trading";
      expected_signal?: "BUY" | "SELL";
      reference_price_usd?: number;
    }
  ) =>
    request<DemoAgentResult>(`/api/v1/demo/accounts/${encodeURIComponent(accountId)}/process`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  monitorDemo: (
    accountId: string,
    payload: { mode: "teacher" | "automatic"; active: boolean; validated: boolean; policy: DemoPolicy }
  ) =>
    request<DemoMonitorResult>(`/api/v1/demo/accounts/${encodeURIComponent(accountId)}/monitor`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Paper trading & portfolios
  paperPerformance: (portfolio: string, signal?: AbortSignal) =>
    request<PaperPerformance>(
      `/api/v1/paper-trading/performance?portfolio=${encodeURIComponent(portfolio)}`,
      undefined, signal
    ),
  portfolio: (portfolio = "default", signal?: AbortSignal) =>
    request<Portfolio>(
      `/api/v1/paper-trading/portfolio?portfolio=${encodeURIComponent(portfolio)}`,
      undefined,
      signal
    ),
  orders: (portfolio = "default", limit = 100, signal?: AbortSignal) =>
    request<PaperOrder[]>(
      `/api/v1/paper-trading/orders?portfolio=${encodeURIComponent(portfolio)}&limit=${limit}`,
      undefined,
      signal
    ),
  monitorPositions: (portfolio = "default") =>
    request<{ refreshed: string[]; errors: Array<{ ticker: string; message: string }>; exits: PaperOrder[] }>(
      `/api/v1/paper-trading/monitor?portfolio=${encodeURIComponent(portfolio)}`,
      { method: "POST" }
    ),
  listPortfolios: (signal?: AbortSignal) =>
    request<PortfolioSummary[]>("/api/v1/portfolios", undefined, signal),
  createPortfolio: (name: string, starting_cash?: number) =>
    request<PortfolioSummary>("/api/v1/portfolios", {
      method: "POST",
      body: JSON.stringify({ name, starting_cash }),
    }),
  portfolioCorrelations: (name: string, tickers?: string[]) => {
    const q = tickers?.length ? `?tickers=${encodeURIComponent(tickers.join(","))}` : "";
    return request<{ tickers: string[]; matrix: Record<string, Record<string, number | null>> }>(
      `/api/v1/portfolios/${encodeURIComponent(name)}/correlations${q}`
    );
  },
  portfolioRiskParity: (name: string, tickers?: string[], window = 20) => {
    const params = new URLSearchParams({ window: String(window) });
    if (tickers?.length) params.set("tickers", tickers.join(","));
    return request<{ tickers: string[]; window: number; weights: Record<string, number> }>(
      `/api/v1/portfolios/${encodeURIComponent(name)}/risk-parity?${params.toString()}`
    );
  },
  rebalancePortfolio: (
    name: string,
    payload: {
      tickers: string[];
      method: "equal" | "risk_parity" | "custom";
      target_weights?: Record<string, number>;
      execute: boolean;
    }
  ) =>
    request<RebalanceResponse>(`/api/v1/portfolios/${encodeURIComponent(name)}/rebalance`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Backtesting & optimization
  runBacktest: (
    ticker: string,
    params: {
      period: string;
      strategy: string;
      initial_cash: number;
      risk_per_trade: number;
      max_position_pct: number;
    },
    signal?: AbortSignal
  ) => {
    const sp = new URLSearchParams({
      period: params.period,
      interval: "1d",
      strategy: params.strategy,
      initial_cash: String(params.initial_cash),
      risk_per_trade: String(params.risk_per_trade),
      max_position_pct: String(params.max_position_pct),
    });
    return request<BacktestResponse>(
      `/api/v1/backtests/${encodeURIComponent(ticker)}?${sp.toString()}`,
      undefined,
      signal
    );
  },
  optimizeStrategy: (
    ticker: string,
    params: { method: "moving_average" | "rsi"; period: string; initial_cash: number },
    signal?: AbortSignal
  ) => {
    const sp = new URLSearchParams({
      method: params.method,
      period: params.period,
      initial_cash: String(params.initial_cash),
      top_n: "10",
    });
    return request<OptimizationResponse>(
      `/api/v1/backtests/${encodeURIComponent(ticker)}/optimize?${sp.toString()}`,
      undefined,
      signal
    );
  },

  // Alerts
  alerts: (acknowledged?: boolean, limit = 100, signal?: AbortSignal) => {
    const sp = new URLSearchParams({ limit: String(limit) });
    if (acknowledged !== undefined) sp.set("acknowledged", String(acknowledged));
    return request<AlertItem[]>(`/api/v1/alerts?${sp.toString()}`, undefined, signal);
  },
  acknowledgeAlert: (id: number) =>
    request<AlertItem>(`/api/v1/alerts/${id}/acknowledge`, { method: "POST" }),

  // Auto trading
  autoStatus: (signal?: AbortSignal) =>
    request<AutoTraderStatus>("/api/v1/auto-trading/status", undefined, signal),
  autoEnable: () => request<AutoTraderStatus>("/api/v1/auto-trading/enable", { method: "POST" }),
  autoDisable: () => request<AutoTraderStatus>("/api/v1/auto-trading/disable", { method: "POST" }),
  autoKillSwitch: (on: boolean) =>
    request<AutoTraderStatus>("/api/v1/auto-trading/kill-switch", {
      method: "POST",
      body: JSON.stringify({ on }),
    }),
  autoConfigure: (config: AutoTraderConfig) =>
    request<AutoTraderStatus>("/api/v1/auto-trading/configure", {
      method: "POST",
      body: JSON.stringify(config),
    }),
  autoRunCycle: () =>
    request<{ decisions: AutoTraderDecision[] }>("/api/v1/auto-trading/run-cycle", {
      method: "POST",
    }),
  autoDecisions: (limit = 50, signal?: AbortSignal) =>
    request<AutoTraderDecision[]>(`/api/v1/auto-trading/decisions?limit=${limit}`, undefined, signal),

  // Telegram
  telegramTest: (message: string) =>
    request<{ ok: boolean; message: string }>("/api/v1/telegram/test", {
      method: "POST",
      body: JSON.stringify({ message }),
    }),
  telegramReport: (portfolio = "default") =>
    request<{ ok: boolean; message: string; report_preview: string }>(
      `/api/v1/telegram/send-report?portfolio=${encodeURIComponent(portfolio)}`,
      {
        method: "POST",
        body: "{}",
      }
    ),
};
