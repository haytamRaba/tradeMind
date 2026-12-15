import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, RefreshCw, ShieldCheck } from "lucide-react";
import { api } from "@/services/api";
import { SignalBadge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { SectionHeader } from "@/components/SectionHeader";
import { PageSkeleton } from "@/components/Skeleton";
import { StatCard } from "@/components/StatCard";
import { StockChart, type Timeframe } from "@/components/StockChart";
import type {
  AutoTraderDecision,
  AutoTraderStatus,
  MarketBar,
  MarketStreamState,
  Page,
  PaperOrder,
  Portfolio,
} from "@/types";
import { mergeMarketBar } from "@/services/historyCache";

const FALLBACK_TICKERS = ["MSFT", "AAPL", "NVDA"];

interface DashboardProps {
  portfolioName: string;
  onNavigate: (page: Page, ticker?: string) => void;
}

export function Dashboard({ portfolioName, onNavigate }: DashboardProps) {
  const [confirmation, setConfirmation] = useState<{
    title: string;
    description: string;
    confirmLabel: string;
    onConfirm: () => void | Promise<void>;
  } | null>(null);
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null);
  const [orders, setOrders] = useState<PaperOrder[]>([]);
  const [status, setStatus] = useState<AutoTraderStatus | null>(null);
  const [decisions, setDecisions] = useState<AutoTraderDecision[]>([]);
  const [chartTicker, setChartTicker] = useState<string>("MSFT");
  const [chartTimeframe, setChartTimeframe] = useState<Timeframe>("1mo");
  const [chartBars, setChartBars] = useState<MarketBar[]>([]);
  const [chartStreamState, setChartStreamState] = useState<MarketStreamState>("connecting");
  const [chartLoading, setChartLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [monitorMsg, setMonitorMsg] = useState("");
  const [monitoring, setMonitoring] = useState(false);

  const loadDashboard = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        const [p, s, d, o] = await Promise.all([
          api.portfolio(portfolioName, signal),
          api.autoStatus(signal).catch(() => null),
          api.autoDecisions(10, signal).catch(() => []),
          api.orders(portfolioName, 8, signal).catch(() => []),
        ]);
        setPortfolio(p);
        setStatus(s);
        setDecisions(d);
        setOrders(o);
        const preferred = p.positions[0]?.ticker ?? s?.watchlist?.[0] ?? "MSFT";
        setChartTicker((prev) => (p.positions.some((pos) => pos.ticker === prev) ? prev : preferred));
      } catch (err: unknown) {
        if ((err as { name?: string })?.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load dashboard");
      } finally {
        setLoading(false);
      }
    },
    [portfolioName]
  );

  useEffect(() => {
    const ctrl = new AbortController();
    loadDashboard(ctrl.signal);
    return () => ctrl.abort();
  }, [loadDashboard]);

  useEffect(() => {
    if (!chartTicker) return;
    const ctrl = new AbortController();
    setChartLoading(true);
    api
      .history(chartTicker, { timeframe: chartTimeframe }, ctrl.signal)
      .then((res) => setChartBars(res.data))
      .catch((err: unknown) => {
        if ((err as { name?: string })?.name !== "AbortError") setChartBars([]);
      })
      .finally(() => setChartLoading(false));
    return () => ctrl.abort();
  }, [chartTicker, chartTimeframe]);

  useEffect(() => {
    if (!chartTicker) return;
    return api.subscribeMarketData(
      chartTicker,
      (bar) => setChartBars((current) => mergeMarketBar(current, bar, chartTimeframe)),
      setChartStreamState
    );
  }, [chartTicker, chartTimeframe]);

  const handleMonitor = async () => {
    setMonitoring(true);
    setMonitorMsg("");
    try {
      const res = await api.monitorPositions(portfolioName);
      setMonitorMsg(
        `Refreshed ${res.refreshed.length} ticker(s); ${res.exits.length} protective exit(s) triggered.`
      );
      await loadDashboard();
    } catch (err: unknown) {
      setMonitorMsg(err instanceof Error ? err.message : "Monitor failed");
    } finally {
      setMonitoring(false);
    }
  };

  const updateAutoStatus = async (request: () => Promise<AutoTraderStatus>) => {
    try {
      setStatus(await request());
      setError("");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not update auto-trading status.");
    }
  };

  const requestAutoEnable = () => {
    setConfirmation({
      title: "Enable auto-trading?",
      description:
        "The service can evaluate its watchlist and submit simulated paper orders during configured cycles.",
      confirmLabel: "Validate & enable",
      onConfirm: () => updateAutoStatus(api.autoEnable),
    });
  };

  const requestKillSwitchChange = () => {
    if (status?.kill_switch) {
      setConfirmation({
        title: "Clear the kill switch?",
        description: "Clearing this guard allows the auto-trader to place paper orders again when enabled.",
        confirmLabel: "Validate & clear",
        onConfirm: () => updateAutoStatus(() => api.autoKillSwitch(false)),
      });
      return;
    }
    void updateAutoStatus(() => api.autoKillSwitch(true));
  };

  if (loading && !portfolio) return <PageSkeleton />;

  const unrealized = Number(portfolio?.unrealized_pnl ?? 0);
  const realized = Number(portfolio?.realized_pnl_today ?? 0);
  const equity = Number(portfolio?.equity ?? 0);
  const cash = Number(portfolio?.cash ?? 0);
  const exposure = Number(portfolio?.market_exposure ?? 0);
  const exposurePct = equity > 0 ? (exposure / equity) * 100 : 0;

  const chartChoices = Array.from(
    new Set([
      ...(portfolio?.positions.map((p) => p.ticker) ?? []),
      ...(status?.watchlist ?? []),
      ...FALLBACK_TICKERS,
    ])
  ).slice(0, 6);

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Dashboard"
        subtitle={`Live overview for paper account "${portfolioName}" and auto-trading guards.`}
        actions={
          <>
            <Button
              variant="secondary"
              size="sm"
              onClick={() =>
                setConfirmation({
                  title: "Check protective stops?",
                  description:
                    "This refreshes open positions and can create simulated exit orders when stop or target levels have been crossed.",
                  confirmLabel: "Validate & check",
                  onConfirm: handleMonitor,
                })
              }
              disabled={monitoring}
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              {monitoring ? "Checking stops…" : "Check stops"}
            </Button>
            <Button variant="secondary" size="sm" onClick={() => loadDashboard()}>
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </Button>
          </>
        }
      />

      <ConfirmDialog
        open={Boolean(confirmation)}
        title={confirmation?.title ?? ""}
        description={confirmation?.description ?? ""}
        confirmLabel={confirmation?.confirmLabel}
        onCancel={() => setConfirmation(null)}
        onConfirm={async () => {
          const pending = confirmation;
          if (!pending) return;
          await pending.onConfirm();
          setConfirmation(null);
        }}
      />

      {error && (
        <div className="panel-white border-sell/40 bg-sell-soft p-3 text-xs text-sell flex items-center justify-between gap-2">
          <span>{error}</span>
          <Button variant="secondary" size="sm" onClick={() => loadDashboard()}>
            Retry
          </Button>
        </div>
      )}

      {monitorMsg && (
        <div className="panel p-3 text-xs text-ink border-l-2 border-l-buy">{monitorMsg}</div>
      )}

      {/* KPI strip */}
      <div className="grid gap-3 grid-cols-1 min-[420px]:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Total equity"
          value={`$${equity.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
          subtitle={portfolio?.starting_cash ? `Start $${Number(portfolio.starting_cash).toLocaleString()}` : undefined}
        />
        <StatCard
          title="Available cash"
          value={`$${cash.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
          subtitle={`${exposurePct.toFixed(1)}% invested ($${exposure.toLocaleString(undefined, { maximumFractionDigits: 0 })})`}
        />
        <StatCard
          title="Realized P&L today"
          value={`${realized >= 0 ? "+" : ""}$${realized.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
          change={`Unrealized ${unrealized >= 0 ? "+" : ""}$${unrealized.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
          changeVariant={unrealized > 0 ? "buy" : unrealized < 0 ? "sell" : "hold"}
        />
        <StatCard
          title="Open positions"
          value={portfolio?.positions.length ?? 0}
          subtitle={`${orders.length} recent order(s)`}
        />
      </div>

      {/* Price Chart + Auto-Trader Guard Card */}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3 pb-2 border-b border-border">
            <span className="h3">Market price action</span>
            <div className="flex flex-wrap items-center gap-1">
              {chartChoices.map((sym) => (
                <button
                  key={sym}
                  type="button"
                  onClick={() => setChartTicker(sym)}
                  className={`px-2 py-0.5 text-[11px] mono rounded border transition ${
                    chartTicker === sym
                      ? "bg-ink text-paper border-ink font-semibold"
                      : "bg-panel text-ink-secondary border-border hover:text-ink"
                  }`}
                >
                  {sym}
                </button>
              ))}
            </div>
          </div>
          <StockChart
            bars={chartBars}
            height={230}
            ticker={chartTicker}
            timeframe={chartTimeframe}
            onTimeframeChange={setChartTimeframe}
            loading={chartLoading}
            streamState={chartStreamState}
          />
        </Card>

        <Card className="flex flex-col justify-between gap-4">
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="h3">Auto-trading engine</span>
              <SignalBadge signal={status?.enabled ? "BUY" : "HOLD"} />
            </div>

            <div className="flex flex-wrap gap-1.5">
              <span className={`badge ${status?.enabled ? "badge-buy" : "badge-muted"}`}>
                {status?.enabled ? "Enabled" : "Paused"}
              </span>
              {status?.dry_run && <span className="badge badge-hold">Dry run</span>}
              {status?.kill_switch && (
                <span className="badge badge-sell">
                  <AlertTriangle className="h-3 w-3" /> Kill switch
                </span>
              )}
            </div>

            <div className="grid grid-cols-2 gap-2 pt-1 text-xs">
              <div className="panel p-2.5">
                <div className="text-[10px] uppercase text-muted">Daily trades</div>
                <div className="mono font-semibold text-sm mt-0.5 tabular-nums">
                  {status?.daily_trade_count ?? 0} / {status?.max_daily_trades ?? 5}
                </div>
              </div>
              <div className="panel p-2.5">
                <div className="text-[10px] uppercase text-muted">Watchlist</div>
                <div className="mono font-semibold text-sm mt-0.5 tabular-nums">
                  {status?.watchlist.length ?? 0} tickers
                </div>
              </div>
            </div>
          </div>

          <div className="space-y-2 pt-2 border-t border-border">
            <div className="grid grid-cols-2 gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={requestAutoEnable}
                disabled={Boolean(status?.enabled)}
              >
                Enable
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void updateAutoStatus(api.autoDisable)}
                disabled={!status?.enabled}
              >
                Pause
              </Button>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <Button
                variant="danger"
                size="sm"
                onClick={requestKillSwitchChange}
              >
                {status?.kill_switch ? "Clear kill" : "Kill switch"}
              </Button>
              <Button variant="primary" size="sm" onClick={() => onNavigate("auto-trading")}>
                Configure
              </Button>
            </div>
          </div>
        </Card>
      </div>

      {/* Positions & Recent Decisions */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card padded={false}>
          <div className="flex items-center justify-between px-4 py-3 border-b border-border">
            <h2 className="h3">Open positions ({portfolio?.positions.length ?? 0})</h2>
            <button
              type="button"
              onClick={() => onNavigate("portfolios")}
              className="text-xs text-buy hover:underline"
            >
              Manage portfolios
            </button>
          </div>
          <div className="table-responsive">
            <table className="table">
              <thead>
                <tr>
                  <th>Ticker</th>
                  <th className="text-right">Qty</th>
                  <th className="text-right">Last</th>
                  <th className="text-right">Stop / Target</th>
                  <th className="text-right">Unrealized</th>
                </tr>
              </thead>
              <tbody>
                {!portfolio?.positions.length ? (
                  <tr>
                    <td colSpan={5} className="text-center text-muted py-6">
                      No open positions in "{portfolioName}". Analyze a ticker to place a paper trade.
                    </td>
                  </tr>
                ) : (
                  portfolio.positions.map((pos) => {
                    const pnl = Number(pos.unrealized_pnl);
                    return (
                      <tr
                        key={pos.ticker}
                        onClick={() => onNavigate("analysis", pos.ticker)}
                        className="cursor-pointer"
                      >
                        <td className="mono font-semibold">{pos.ticker}</td>
                        <td className="text-right mono tabular-nums">{Number(pos.quantity)}</td>
                        <td className="text-right mono tabular-nums">
                          ${Number(pos.latest_price).toFixed(2)}
                        </td>
                        <td className="text-right mono text-xs text-muted tabular-nums">
                          ${Number(pos.stop_loss).toFixed(2)} /{" "}
                          {pos.take_profit ? `$${Number(pos.take_profit).toFixed(2)}` : "–"}
                        </td>
                        <td
                          className={`text-right mono tabular-nums font-medium ${
                            pnl >= 0 ? "text-buy" : "text-sell"
                          }`}
                        >
                          {pnl >= 0 ? "+" : ""}${pnl.toFixed(2)}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </Card>

        <Card padded={false}>
          <div className="flex items-center justify-between px-4 py-3 border-b border-border">
            <h2 className="h3">Recent auto decisions ({decisions.length})</h2>
            <button
              type="button"
              onClick={() => onNavigate("auto-trading")}
              className="text-xs text-buy hover:underline"
            >
              Run cycle
            </button>
          </div>
          <div className="table-responsive">
            <table className="table">
              <thead>
                <tr>
                  <th>Ticker</th>
                  <th>Action</th>
                  <th className="text-right">Conf</th>
                  <th>Reason</th>
                </tr>
              </thead>
              <tbody>
                {decisions.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="text-center text-muted py-6">
                      No cycle decisions recorded yet. Run a cycle from Auto Trading.
                    </td>
                  </tr>
                ) : (
                  decisions.slice(0, 8).map((d, idx) => (
                    <tr
                      key={`${d.ticker}-${idx}`}
                      onClick={() => onNavigate("analysis", d.ticker)}
                      className="cursor-pointer"
                    >
                      <td className="mono font-semibold">{d.ticker}</td>
                      <td>
                        <SignalBadge signal={d.action} />
                      </td>
                      <td className="text-right mono tabular-nums text-muted">
                        {(d.confidence * 100).toFixed(0)}%
                      </td>
                      <td className="text-xs text-ink-secondary">
                        {d.reason} {d.dry_run ? "(dry run)" : ""}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </div>
  );
}
