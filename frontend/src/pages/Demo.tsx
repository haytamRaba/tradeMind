import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  Bot,
  CheckCircle2,
  Play,
  Radar,
  RefreshCw,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";
import { api } from "@/services/api";
import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Input } from "@/components/Input";
import { SectionHeader } from "@/components/SectionHeader";
import { SignalBadge } from "@/components/Badge";
import { StockChart, type Timeframe } from "@/components/StockChart";
import { TickerSelector } from "@/components/TickerSelector";
import { MoroccoMarketView } from "@/components/MoroccoMarketView";
import { TradingWorkflow } from "@/components/TradingWorkflow";
import { PaperTradingReview } from "@/components/PaperTradingReview";
import { mergeMarketBar } from "@/services/historyCache";
import type {
  AutoTraderDecision,
  BacktestResponse,
  DemoAccount,
  DemoAgentResult,
  DemoMonitorResult,
  DemoPolicy,
  MarketBar,
  MarketStreamState,
  Page,
} from "@/types";

const ACCOUNT_KEY = "trademind_demo_account_id";
const INITIALIZED_KEY = "trademind_demo_initialized";
const POLICY_KEY = "trademind_demo_policy";
const MODE_KEY = "trademind_demo_mode";
const ACTIVE_KEY = "trademind_demo_active";

const DEFAULT_POLICY: DemoPolicy = {
  starting_balance_mad: 10_000,
  risk_per_trade_pct: 0.01,
  max_position_pct: 0.10,
  max_portfolio_exposure_pct: 0.50,
  max_daily_loss_pct: 0.03,
  max_open_positions: 5,
  max_trades_per_day: 10,
  cooldown_minutes: 15,
  max_holding_days: 20,
  research_period: "6mo",
};

function readPolicy(): DemoPolicy {
  try {
    const parsed = JSON.parse(localStorage.getItem(POLICY_KEY) ?? "null") as Partial<DemoPolicy> | null;
    return parsed ? { ...DEFAULT_POLICY, ...parsed } : DEFAULT_POLICY;
  } catch {
    return DEFAULT_POLICY;
  }
}

function newAccountId(): string {
  if (window.crypto?.randomUUID) return window.crypto.randomUUID().replaceAll("-", "");
  const bytes = new Uint8Array(16);
  window.crypto.getRandomValues(bytes);
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

function mad(value: number): string {
  return `${new Intl.NumberFormat("fr-MA", { maximumFractionDigits: 2 }).format(value)} DH`;
}

function convertBar(bar: MarketBar, rate: number): MarketBar {
  return { ...bar, open: bar.open * rate, high: bar.high * rate, low: bar.low * rate, close: bar.close * rate };
}

interface DemoProps {
  onNavigate?: (page: Page) => void;
}

export function Demo({ onNavigate }: DemoProps) {
  const [accountId, setAccountId] = useState("");
  const [initialized, setInitialized] = useState(false);
  const [account, setAccount] = useState<DemoAccount | null>(null);
  const [policy, setPolicy] = useState<DemoPolicy>(readPolicy);
  const [mode, setMode] = useState<"teacher" | "automatic">(() =>
    localStorage.getItem(MODE_KEY) === "automatic" ? "automatic" : "teacher"
  );
  const [active, setActive] = useState(() => localStorage.getItem(ACTIVE_KEY) === "true");
  const [ticker, setTicker] = useState("MSFT");
  const [requestText, setRequestText] = useState("Analyze the setup, risks, and whether a paper action fits my demo rules.");
  const [result, setResult] = useState<DemoAgentResult | null>(null);
  const [pendingProcess, setPendingProcess] = useState<Parameters<typeof api.processDemoRequest>[1] | null>(null);
  const [monitorResult, setMonitorResult] = useState<DemoMonitorResult | null>(null);
  const [bars, setBars] = useState<MarketBar[]>([]);
  const [streamState, setStreamState] = useState<MarketStreamState>("connecting");
  const [timeframe, setTimeframe] = useState<Timeframe>("3mo");
  const [watchlist, setWatchlist] = useState("MSFT, AAPL, NVDA");
  const [scanResults, setScanResults] = useState<AutoTraderDecision[]>([]);
  const [backtest, setBacktest] = useState<BacktestResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [confirm, setConfirm] = useState<{
    title: string;
    description: string;
    confirmLabel: string;
    action: () => Promise<void>;
  } | null>(null);
  const fxRateRef = useRef(0);

  const savePolicy = (next: DemoPolicy) => {
    setPolicy(next);
    localStorage.setItem(POLICY_KEY, JSON.stringify(next));
  };

  useEffect(() => {
    let id = localStorage.getItem(ACCOUNT_KEY);
    if (!id) {
      id = newAccountId();
      localStorage.setItem(ACCOUNT_KEY, id);
    }
    setAccountId(id);
    const wasInitialized = localStorage.getItem(INITIALIZED_KEY) === id;
    setInitialized(wasInitialized);
    if (!wasInitialized) return;

    const controller = new AbortController();
    api.demoAccount(id, controller.signal)
      .then(setAccount)
      .catch((err: unknown) => {
        if ((err as { name?: string })?.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Could not load demo account");
        localStorage.removeItem(INITIALIZED_KEY);
        setInitialized(false);
      });
    return () => controller.abort();
  }, []);

  const refreshAccount = useCallback(async () => {
    if (!accountId || !initialized) return;
    try {
      setAccount(await api.demoAccount(accountId));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not refresh demo balance");
    }
  }, [accountId, initialized]);

  const startDemo = async () => {
    setBusy(true);
    setError("");
    try {
      const created = await api.initializeDemo(accountId, policy);
      localStorage.setItem(INITIALIZED_KEY, accountId);
      setAccount(created);
      setInitialized(true);
      setNotice("Demo account created with your selected MAD starting balance.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not create demo account");
    } finally {
      setBusy(false);
    }
  };

  const runRequest = async (payload: Parameters<typeof api.processDemoRequest>[1]) => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const next = await api.processDemoRequest(accountId, payload);
      fxRateRef.current = next.quote_to_mad_rate ?? next.usd_mad_rate;
      setResult(next);
      setPendingProcess(payload.mode === "teacher" && !payload.validated && ["BUY", "SELL"].includes(next.signal) ? payload : null);
      if (next.execution) {
        setNotice(`${next.execution.side} paper action: ${next.execution.status}.`);
        await refreshAccount();
      } else if (payload.mode === "teacher" && ["BUY", "SELL"].includes(next.signal)) {
        setNotice("The teacher agent prepared an explained plan. Validate it below to place a paper order.");
      } else {
        setNotice("Analysis complete. The current signal does not call for an order.");
      }
      return next;
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "The demo agent could not process this request");
      return null;
    } finally {
      setBusy(false);
    }
  };

  const submitRequest = async () => {
    if (!ticker.trim() || !requestText.trim()) {
      setError("Choose a ticker and describe the analysis request.");
      return;
    }
    if (mode === "automatic" && !active) {
      setError("Activate the demo agent before using automatic mode.");
      return;
    }
    await runRequest({
      ticker,
      request: requestText,
      request_id: newAccountId(),
      mode,
      active,
      validated: false,
      policy,
    });
  };

  const validatePlan = async () => {
    if (!pendingProcess) return;
    await runRequest({
      ...pendingProcess,
      validated: true,
      ...(result && (result.signal === "BUY" || result.signal === "SELL")
        ? { expected_signal: result.signal, reference_price_usd: result.price_usd } : {}),
    });
  };

  const monitor = async (validated: boolean) => {
    setBusy(true);
    setError("");
    try {
      const response = await api.monitorDemo(accountId, { mode, active, validated, policy });
      setMonitorResult(response);
      await refreshAccount();
      setNotice(response.exits.length ? `${response.exits.length} protective exit(s) were paper-executed.` : "No stop, target, or time-stop exit was due.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not monitor demo positions");
    } finally {
      setBusy(false);
    }
  };

  const requestMonitor = () => {
    if (mode === "automatic" && active) {
      void monitor(false);
      return;
    }
    setConfirm({
      title: "Validate demo exit checks?",
      description: "The agent will check every open demo position for its stop, target, and maximum holding time, then simulate any due exits in DH.",
      confirmLabel: "Validate and check exits",
      action: () => monitor(true),
    });
  };

  const changeMode = (next: "teacher" | "automatic") => {
    if (next === "teacher") {
      setMode("teacher");
      setActive(false);
      localStorage.setItem(MODE_KEY, "teacher");
      localStorage.setItem(ACTIVE_KEY, "false");
      return;
    }
    if (next === "automatic" && !active) {
      setConfirm({
        title: "Activate automatic demo mode?",
        description: "After activation, each request you submit can place simulated paper orders from its analysis signal. The agent will still obey the demo risk limits and cannot access a live broker.",
        confirmLabel: "Validate and activate demo mode",
        action: async () => {
          setMode("automatic");
          setActive(true);
          localStorage.setItem(MODE_KEY, "automatic");
          localStorage.setItem(ACTIVE_KEY, "true");
        },
      });
      return;
    }
    setMode(next);
    localStorage.setItem(MODE_KEY, next);
  };

  const deactivate = () => {
    setActive(false);
    localStorage.setItem(ACTIVE_KEY, "false");
    if (mode === "automatic") {
      setMode("teacher");
      localStorage.setItem(MODE_KEY, "teacher");
    }
  };

  const runScan = async () => {
    setBusy(true);
    setError("");
    try {
      const response = await api.scan(watchlist);
      setScanResults(response.results.map((row) => ({
        ticker: row.ticker,
        action: row.signal,
        confidence: row.confidence,
        reason: `Ensemble score ${row.score.toFixed(3)}`,
        signal: row.signal,
        score: row.score,
        dry_run: true,
        executed: false,
        order_id: null,
      })));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Signal scan failed");
    } finally {
      setBusy(false);
    }
  };

  const runBacktest = async () => {
    const rate = result?.quote_to_mad_rate ?? result?.usd_mad_rate ?? account?.usd_mad_rate;
    if (!rate) {
      setError("Run a research request first so the backtest can convert your DH balance into the ticker quote currency.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      setBacktest(await api.runBacktest(ticker, {
        period: policy.research_period,
        strategy: "consensus",
        initial_cash: policy.starting_balance_mad / rate,
        risk_per_trade: policy.risk_per_trade_pct,
        max_position_pct: policy.max_position_pct,
      }));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Backtest failed");
    } finally {
      setBusy(false);
    }
  };

  const selectTimeframe = async (next: Timeframe) => {
    setTimeframe(next);
    if (!ticker || !fxRateRef.current) return;
    try {
      const history = await api.history(ticker, { timeframe: next });
      setBars(history.data.map((bar) => convertBar(bar, fxRateRef.current)));
    } catch {
      // Keep the previous graph when a new history window is unavailable.
    }
  };

  useEffect(() => {
    if (!result || result.ticker !== ticker || !fxRateRef.current) return;
    const controller = new AbortController();
    api.history(ticker, { timeframe: timeframe as "1mo" | "3mo" | "6mo" | "1y" }, controller.signal)
      .then((history) => setBars(history.data.map((bar) => convertBar(bar, fxRateRef.current))))
      .catch(() => {});
    return () => controller.abort();
  }, [result, ticker, timeframe]);

  useEffect(() => {
    if (!result || result.ticker !== ticker || !fxRateRef.current) return;
    return api.subscribeMarketData(
      ticker,
      (bar) => setBars((current) => mergeMarketBar(current, convertBar(bar, fxRateRef.current), timeframe)),
      setStreamState
    );
  }, [result, ticker, timeframe]);

  useEffect(() => {
    if (!initialized || !accountId || mode !== "automatic" || !active) return;
    const timer = window.setInterval(() => {
      api.monitorDemo(accountId, { mode: "automatic", active: true, validated: false, policy })
        .then((response) => {
          if (response.exits.length) {
            setMonitorResult(response);
            void refreshAccount();
            setNotice(`${response.exits.length} time/price protective exit(s) paper-executed.`);
          }
        })
        .catch(() => {});
    }, 60_000);
    return () => window.clearInterval(timer);
  }, [initialized, accountId, mode, active, policy, refreshAccount]);

  const updateNumber = (key: keyof DemoPolicy, value: string) => {
    const number = Number(value);
    if (Number.isFinite(number)) savePolicy({ ...policy, [key]: number } as DemoPolicy);
  };

  const newAccount = () => {
    setConfirm({
      title: "Start a new demo account?",
      description: "A new 10,000 DH account will be created. The existing account and its simulated history remain saved under its random browser ID.",
      confirmLabel: "Create new demo account",
      action: async () => {
        const id = newAccountId();
        localStorage.setItem(ACCOUNT_KEY, id);
        localStorage.removeItem(INITIALIZED_KEY);
        setAccountId(id);
        setAccount(null);
        setResult(null);
        setInitialized(false);
        setActive(false);
        setMode("teacher");
        localStorage.setItem(ACTIVE_KEY, "false");
        localStorage.setItem(MODE_KEY, "teacher");
        setPolicy({ ...policy, starting_balance_mad: 10_000 });
        localStorage.setItem(POLICY_KEY, JSON.stringify({ ...policy, starting_balance_mad: 10_000 }));
      },
    });
  };

  if (!initialized) {
    return (
      <div className="space-y-6">
        <SectionHeader title="Trading lab" subtitle="Create a private-by-browser simulated trading account. The default starting balance is 10,000 DH." />
        <MoroccoMarketView />
        <Card className="max-w-3xl" header={<h2 className="h3">Set up your demo account</h2>}>
          <div className="grid gap-4 sm:grid-cols-2">
            <Input label="Starting balance (DH)" type="number" min="100" max="100000000" step="100" value={String(policy.starting_balance_mad)} onChange={(event) => updateNumber("starting_balance_mad", event.target.value)} />
            <label className="space-y-1 text-xs text-ink-secondary"><span>Research history</span><select className="input w-full" value={policy.research_period} onChange={(event) => savePolicy({ ...policy, research_period: event.target.value as DemoPolicy["research_period"] })}><option value="1mo">1 month</option><option value="3mo">3 months</option><option value="6mo">6 months</option><option value="1y">1 year</option></select></label>
          </div>
          <p className="mt-4 rounded border border-border bg-panel p-3 text-xs leading-relaxed text-ink-secondary">All simulated cash, position values, risk limits, and fills use DH/MAD. The demo converts USD-denominated Yahoo Finance quotes using a fetched USD/MAD rate. Market-data and FX quotes can be delayed. No live brokerage orders are available.</p>
          {error && <p className="mt-3 text-xs text-sell">{error}</p>}
          <Button className="mt-4" variant="primary" onClick={startDemo} disabled={busy || policy.starting_balance_mad < 100}><Play className="h-3.5 w-3.5" />{busy ? "Creating account…" : `Start with ${mad(policy.starting_balance_mad)}`}</Button>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Trading lab"
        subtitle="Ask the agent to analyze a ticker, learn from its reasoning, and validate simulated actions in DH."
        actions={<Button variant="secondary" size="sm" onClick={newAccount}><RefreshCw className="h-3.5 w-3.5" />New demo account</Button>}
      />

      <TradingWorkflow
        ticker={ticker} setTicker={setTicker} requestText={requestText} setRequestText={setRequestText}
        policy={policy} account={account} savePolicy={savePolicy} onRun={async (payload) => {
          const next = await runRequest(payload);
          setPendingProcess(null);
          return next;
        }} createRequestId={newAccountId}
      />

      <MoroccoMarketView />

      {account && <PaperTradingReview portfolio={account.portfolio}
        refreshToken={`${result?.execution?.order_id ?? ""}:${account.cash}:${monitorResult?.exits.length ?? 0}`} />}

      <ConfirmDialog
        open={Boolean(confirm)}
        title={confirm?.title ?? "Confirm demo action"}
        description={confirm?.description ?? ""}
        confirmLabel={confirm?.confirmLabel}
        onCancel={() => setConfirm(null)}
        onConfirm={async () => {
          const current = confirm;
          if (!current) return;
          await current.action();
          setConfirm(null);
        }}
      />

      {(error || notice) && <div className={`panel border-l-2 p-3 text-xs ${error ? "border-l-sell text-sell" : "border-l-buy text-ink"}`}>{error || notice}</div>}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          ["Starting balance", account ? mad(account.starting_balance) : "—"],
          ["Available cash", account ? mad(account.cash) : "—"],
          ["Demo equity", account ? mad(account.equity) : "—"],
          ["Today’s realized P/L", account ? mad(account.realized_pnl_today) : "—"],
        ].map(([label, value]) => <Card key={label}><span className="label">{label}</span><p className="mono mt-2 text-xl font-bold tabular-nums">{value}</p></Card>)}
      </div>

      <div className="grid gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-7" header={<div className="flex items-center justify-between gap-2"><div><h2 className="h3 flex items-center gap-2"><Bot className="h-4 w-4" />Demo agent</h2><p className="mt-1 text-xs text-ink-secondary">One submitted request runs a fresh research pass for the selected ticker.</p></div><Badge variant={mode === "automatic" && active ? "buy" : "muted"}>{mode === "automatic" && active ? "Automatic demo active" : "Paper only"}</Badge></div>}>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="space-y-1 text-xs text-ink-secondary"><span>Agent mode</span><select className="input w-full" value={mode} onChange={(event) => changeMode(event.target.value as "teacher" | "automatic")}><option value="teacher">Teacher mode · explain, then validate</option><option value="automatic">Automatic demo · paper orders</option></select></label>
            <div className="flex items-end">{mode === "automatic" && active ? <Button variant="secondary" onClick={deactivate}><ShieldCheck className="h-3.5 w-3.5" />Deactivate automatic mode</Button> : <p className="pb-2 text-[11px] text-muted">Teacher mode waits for your validation before every trade.</p>}</div>
          </div>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <TickerSelector value={ticker} onChange={setTicker} />
            <label className="space-y-1 text-xs text-ink-secondary"><span>Research history</span><select className="input w-full" value={policy.research_period} onChange={(event) => savePolicy({ ...policy, research_period: event.target.value as DemoPolicy["research_period"] })}><option value="1mo">1 month</option><option value="3mo">3 months</option><option value="6mo">6 months</option><option value="1y">1 year</option></select></label>
          </div>
          <label className="mt-3 block space-y-1 text-xs text-ink-secondary"><span>Your request</span><textarea className="input min-h-24 w-full resize-y" maxLength={1000} value={requestText} onChange={(event) => setRequestText(event.target.value)} placeholder="Explain the trend, downside risks, and whether the signal fits my rules." /></label>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <Button variant="primary" onClick={submitRequest} disabled={busy || (mode === "automatic" && !active)}><Activity className="h-3.5 w-3.5" />{busy ? "Analyzing…" : mode === "automatic" ? "Analyze and process request" : "Ask teacher agent"}</Button>
            <span className="text-[10px] text-muted">Automatic mode only runs after a separate activation confirmation.</span>
          </div>
        </Card>

        <Card className="lg:col-span-5" header={<div className="flex items-center justify-between"><h2 className="h3 flex items-center gap-2"><ShieldCheck className="h-4 w-4" />Demo guardrails</h2><button className="text-[11px] text-ink-secondary underline" onClick={() => onNavigate?.("settings")}>Configurations</button></div>}>
          <div className="grid grid-cols-2 gap-2">
            <Input label="Risk per trade (%)" type="number" min="0.1" max="5" step="0.1" value={String(policy.risk_per_trade_pct * 100)} onChange={(event) => updateNumber("risk_per_trade_pct", String(Number(event.target.value) / 100))} />
            <Input label="Max position (%)" type="number" min="1" max="50" step="1" value={String(policy.max_position_pct * 100)} onChange={(event) => updateNumber("max_position_pct", String(Number(event.target.value) / 100))} />
            <Input label="Max total exposure (%)" type="number" min="1" max="90" step="1" value={String(policy.max_portfolio_exposure_pct * 100)} onChange={(event) => updateNumber("max_portfolio_exposure_pct", String(Number(event.target.value) / 100))} />
            <Input label="Daily loss limit (%)" type="number" min="0.1" max="20" step="0.1" value={String(policy.max_daily_loss_pct * 100)} onChange={(event) => updateNumber("max_daily_loss_pct", String(Number(event.target.value) / 100))} />
            <Input label="Max open positions" type="number" min="1" max="20" step="1" value={String(policy.max_open_positions)} onChange={(event) => updateNumber("max_open_positions", event.target.value)} />
            <Input label="Trades per day" type="number" min="1" max="100" step="1" value={String(policy.max_trades_per_day)} onChange={(event) => updateNumber("max_trades_per_day", event.target.value)} />
            <Input label="Cooldown (minutes)" type="number" min="0" max="1440" step="5" value={String(policy.cooldown_minutes)} onChange={(event) => updateNumber("cooldown_minutes", event.target.value)} />
            <Input label="Maximum holding (days)" type="number" min="1" max="365" step="1" value={String(policy.max_holding_days)} onChange={(event) => updateNumber("max_holding_days", event.target.value)} />
          </div>
          <p className="mt-3 text-[10px] leading-relaxed text-muted">Server-wide risk limits can impose stricter ceilings than these demo settings.</p>
        </Card>
      </div>

      {result && (
        <div className="grid gap-4 lg:grid-cols-12">
          <Card className="lg:col-span-7" header={<div className="flex items-center justify-between gap-2"><h2 className="h3">{result.ticker} research and chart</h2><SignalBadge signal={result.signal} /></div>}>
            <div className="mb-4 grid gap-2 sm:grid-cols-3">
              <div className="panel p-2.5"><span className="label">Reference price</span><p className="mono mt-1 font-semibold">{mad(result.price_mad)}</p></div>
              <div className="panel p-2.5"><span className="label">USD/MAD rate</span><p className="mono mt-1 font-semibold">{result.usd_mad_rate.toFixed(4)}</p></div>
              <div className="panel p-2.5"><span className="label">Stop / target</span><p className="mono mt-1 text-xs">{result.analysis.proposed_stop_loss ? mad(result.analysis.proposed_stop_loss * (result.quote_to_mad_rate ?? result.usd_mad_rate)) : "—"} / {result.analysis.proposed_take_profit ? mad(result.analysis.proposed_take_profit * (result.quote_to_mad_rate ?? result.usd_mad_rate)) : "—"}</p></div>
            </div>
            <StockChart bars={bars} ticker={result.ticker} timeframe={timeframe} onTimeframeChange={selectTimeframe} signal={result.signal.toLowerCase() === "buy" ? "buy" : result.signal.toLowerCase() === "sell" ? "sell" : "hold"} streamState={streamState} currencyLabel="DH " height={230} />
            <div className="mt-4 rounded border border-border bg-panel p-3 text-xs leading-relaxed text-ink-secondary">{result.review.summary}</div>
            <div className="mt-3 grid gap-2 sm:grid-cols-2">{result.review.evidence.map((item, index) => <div key={`${item.source}-${index}`} className="panel p-3 text-xs"><span className="label">{item.source} · {item.category}</span><p className="mt-1 leading-relaxed text-ink-secondary">{item.content}</p></div>)}</div>
            <div className="mt-3 panel p-3"><h3 className="text-xs font-semibold">Teacher explanation</h3><p className="mt-1 text-xs leading-relaxed text-ink-secondary">{result.rationale}</p></div>
            {pendingProcess && <Button className="mt-4" variant="primary" onClick={() => setConfirm({ title: `Validate ${result.signal} paper action for ${result.ticker}?`, description: `The agent will run fresh research and submit a simulated order to your ${mad(account?.cash ?? 0)} demo account. The price and protective levels will be converted to DH using the current USD/MAD quote.`, confirmLabel: "Validate and paper trade", action: validatePlan })} disabled={busy}><CheckCircle2 className="h-3.5 w-3.5" />Validate teacher plan</Button>}
            {result.execution && <p className="mt-3 rounded border border-buy/30 bg-buy-soft p-3 text-xs text-ink">Paper result: <strong>{result.execution.side} · {result.execution.status}</strong> · {result.execution.message}</p>}
          </Card>

          <Card className="lg:col-span-5" header={<div className="flex items-center justify-between gap-2"><h2 className="h3">Open demo positions</h2><Button variant="secondary" size="sm" onClick={requestMonitor} disabled={busy || !account?.positions.length}><ShieldCheck className="h-3.5 w-3.5" />Check exits</Button></div>}>
            {account?.positions.length ? <div className="space-y-2">{account.positions.map((position) => <div key={position.ticker} className="panel flex items-center justify-between gap-3 p-3 text-xs"><div><span className="mono font-semibold">{position.ticker}</span><p className="mt-1 text-muted">{position.quantity} shares · stop {mad(position.stop_loss)}</p></div><div className="text-right"><p className="mono font-semibold">{mad(position.market_value)}</p><p className={position.unrealized_pnl >= 0 ? "text-buy" : "text-sell"}>{mad(position.unrealized_pnl)}</p></div></div>)}</div> : <p className="py-8 text-center text-xs text-muted">No open positions in this demo account yet.</p>}
            {monitorResult && <p className="mt-3 text-[11px] text-ink-secondary">Checked {monitorResult.checked.length} position(s); {monitorResult.exits.length} exit(s), {monitorResult.errors.length} quote error(s).</p>}
          </Card>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card header={<div className="flex items-center justify-between gap-2"><h2 className="h3 flex items-center gap-2"><Radar className="h-4 w-4" />Signal scan</h2><Button variant="secondary" size="sm" onClick={runScan} disabled={busy}><Play className="h-3.5 w-3.5" />Scan</Button></div>}>
          <label className="block space-y-1 text-xs text-ink-secondary"><span>Comma-separated tickers</span><input className="input w-full" value={watchlist} maxLength={300} onChange={(event) => setWatchlist(event.target.value)} /></label>
          {scanResults.length > 0 && <div className="mt-3 divide-y divide-border">{scanResults.map((row) => <div key={row.ticker} className="flex items-center justify-between py-2 text-xs"><span className="mono font-semibold">{row.ticker}</span><SignalBadge signal={row.signal} /><span className="text-muted">{(row.confidence * 100).toFixed(0)}% confidence</span></div>)}</div>}
          <p className="mt-2 text-[10px] text-muted">Analysis only. Scans never submit orders.</p>
        </Card>

        <Card header={<div className="flex items-center justify-between gap-2"><h2 className="h3 flex items-center gap-2"><TrendingUp className="h-4 w-4" />Strategy backtest</h2><Button variant="secondary" size="sm" onClick={runBacktest} disabled={busy}><Play className="h-3.5 w-3.5" />Run consensus test</Button></div>}>
          <p className="text-xs leading-relaxed text-ink-secondary">Test the selected ticker over {policy.research_period}. Results are historical simulations and do not place orders.</p>
          {backtest && <div className="mt-3 grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">{[["Strategy return", `${backtest.total_return_pct.toFixed(2)}%`], ["Buy & hold", `${backtest.buy_and_hold_return_pct.toFixed(2)}%`], ["Max drawdown", `${backtest.max_drawdown_pct.toFixed(2)}%`], ["Trades", String(backtest.total_trades)]].map(([label, value]) => <div key={label} className="panel p-2"><span className="label">{label}</span><p className="mono mt-1 font-semibold">{value}</p></div>)}</div>}
        </Card>
      </div>

    </div>
  );
}
