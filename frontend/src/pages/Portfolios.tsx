import { useCallback, useEffect, useState } from "react";
import { Plus, RefreshCw, Scale, ShieldCheck } from "lucide-react";
import { api } from "@/services/api";
import { SignalBadge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Input } from "@/components/Input";
import { SectionHeader } from "@/components/SectionHeader";
import { PageSkeleton } from "@/components/Skeleton";
import type { PaperOrder, Portfolio, PortfolioSummary, RebalanceResponse } from "@/types";

interface PortfoliosProps {
  activePortfolio: string;
  onSelectPortfolio: (name: string) => void;
  onPortfoliosChanged: () => void;
}

export function Portfolios({
  activePortfolio,
  onSelectPortfolio,
  onPortfoliosChanged,
}: PortfoliosProps) {
  const [confirmation, setConfirmation] = useState<{
    title: string;
    description: string;
    confirmLabel: string;
    onConfirm: () => void | Promise<void>;
  } | null>(null);
  const [summaries, setSummaries] = useState<PortfolioSummary[]>([]);
  const [snapshot, setSnapshot] = useState<Portfolio | null>(null);
  const [orders, setOrders] = useState<PaperOrder[]>([]);
  const [newName, setNewName] = useState("");
  const [newCash, setNewCash] = useState("100000");
  const [creating, setCreating] = useState(false);

  // Risk & Rebalance tools
  const [tickersInput, setTickersInput] = useState("MSFT, AAPL, NVDA");
  const [corrMatrix, setCorrMatrix] = useState<{
    tickers: string[];
    matrix: Record<string, Record<string, number | null>>;
  } | null>(null);
  const [rebalanceMethod, setRebalanceMethod] = useState<"equal" | "risk_parity">("equal");
  const [rebalanceResult, setRebalanceResult] = useState<RebalanceResponse | null>(null);
  const [toolBusy, setToolBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState<{ text: string; isError?: boolean } | null>(null);

  const loadAll = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      try {
        const [list, snap, ord] = await Promise.all([
          api.listPortfolios(signal),
          api.portfolio(activePortfolio, signal),
          api.orders(activePortfolio, 50, signal),
        ]);
        setSummaries(list);
        setSnapshot(snap);
        setOrders(ord);
        if (snap.positions.length >= 2) {
          setTickersInput(snap.positions.map((p) => p.ticker).join(", "));
        }
      } catch (err: unknown) {
        if ((err as { name?: string })?.name === "AbortError") return;
        setMessage({
          text: err instanceof Error ? err.message : "Failed to load portfolio data",
          isError: true,
        });
      } finally {
        setLoading(false);
      }
    },
    [activePortfolio]
  );

  useEffect(() => {
    const ctrl = new AbortController();
    loadAll(ctrl.signal);
    return () => ctrl.abort();
  }, [loadAll]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = newName.trim().toLowerCase();
    if (!clean) return;
    setCreating(true);
    setMessage(null);
    try {
      await api.createPortfolio(clean, Number(newCash) || 100_000);
      setNewName("");
      onPortfoliosChanged();
      onSelectPortfolio(clean);
      setMessage({ text: `Portfolio "${clean}" created.` });
    } catch (err: unknown) {
      setMessage({
        text: err instanceof Error ? err.message : "Failed to create portfolio",
        isError: true,
      });
    } finally {
      setCreating(false);
    }
  };

  const parsedTickers = tickersInput
    .split(",")
    .map((t) => t.trim().toUpperCase())
    .filter(Boolean);

  const runCorrelations = async () => {
    setToolBusy(true);
    setMessage(null);
    try {
      const res = await api.portfolioCorrelations(activePortfolio, parsedTickers);
      setCorrMatrix(res);
    } catch (err: unknown) {
      setMessage({
        text: err instanceof Error ? err.message : "Correlation failed",
        isError: true,
      });
    } finally {
      setToolBusy(false);
    }
  };

  const runRebalance = async (execute: boolean) => {
    setToolBusy(true);
    setMessage(null);
    try {
      const res = await api.rebalancePortfolio(activePortfolio, {
        tickers: parsedTickers,
        method: rebalanceMethod,
        execute,
      });
      setRebalanceResult(res);
      if (execute) {
        setMessage({ text: `Rebalance executed (${res.executed.length} orders).` });
        await loadAll();
      }
    } catch (err: unknown) {
      setMessage({
        text: err instanceof Error ? err.message : "Rebalance failed",
        isError: true,
      });
    } finally {
      setToolBusy(false);
    }
  };

  const handleMonitor = async () => {
    setToolBusy(true);
    setMessage(null);
    try {
      const res = await api.monitorPositions(activePortfolio);
      setMessage({
        text: `Checked ${res.refreshed.length} position(s); ${res.exits.length} protective exit(s) triggered.`,
      });
      await loadAll();
    } catch (err: unknown) {
      setMessage({ text: err instanceof Error ? err.message : "Monitor failed", isError: true });
    } finally {
      setToolBusy(false);
    }
  };

  if (loading && !snapshot) return <PageSkeleton />;

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Portfolios & Risk Controls"
        subtitle="Manage multi-account paper portfolios, inspect order history, compute correlations, and rebalance."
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
              disabled={toolBusy}
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              Monitor stops
            </Button>
            <Button variant="secondary" size="sm" onClick={() => loadAll()}>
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

      {message && (
        <div
          className={`panel p-3 text-xs border-l-2 ${
            message.isError ? "border-l-sell text-sell" : "border-l-buy text-ink"
          }`}
        >
          {message.text}
        </div>
      )}

      {/* Account switcher + Create portfolio */}
      <div className="grid gap-4 lg:grid-cols-12">
        <Card padded={false} className="lg:col-span-8">
          <div className="px-4 py-3 border-b border-border">
            <h2 className="h3">Paper accounts ({summaries.length})</h2>
          </div>
          <div className="table-responsive">
            <table className="table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th className="text-right">Equity</th>
                  <th className="text-right">Cash</th>
                  <th className="text-right">Exposure</th>
                  <th className="text-right">Positions</th>
                </tr>
              </thead>
              <tbody>
                {summaries.map((s) => {
                  const selected = s.name === activePortfolio;
                  return (
                    <tr
                      key={s.name}
                      onClick={() => onSelectPortfolio(s.name)}
                      className={`cursor-pointer ${selected ? "bg-buy-soft/60" : ""}`}
                    >
                      <td className="mono font-semibold">
                        {s.name}
                        {selected && (
                          <span className="ml-2 badge badge-buy">Active</span>
                        )}
                      </td>
                      <td className="text-right mono tabular-nums">
                        ${s.equity.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                      </td>
                      <td className="text-right mono tabular-nums text-ink-secondary">
                        ${s.cash.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                      </td>
                      <td className="text-right mono tabular-nums text-muted">
                        ${s.market_exposure.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                      </td>
                      <td className="text-right mono tabular-nums">{s.positions}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="lg:col-span-4" header={<h2 className="h3">Create named account</h2>}>
          <form onSubmit={handleCreate} className="space-y-3">
            <Input
              label="Account name"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="e.g. momentum"
              required
            />
            <Input
              label="Starting cash (USD)"
              type="number"
              min={100}
              step={1000}
              value={newCash}
              onChange={(e) => setNewCash(e.target.value)}
            />
            <Button type="submit" variant="primary" className="w-full" disabled={creating}>
              <Plus className="h-3.5 w-3.5" />
              {creating ? "Creating…" : "Create portfolio"}
            </Button>
          </form>
        </Card>
      </div>

      {/* Allocation, Correlation & Rebalance */}
      <Card header={<h2 className="h3">Correlation &amp; Rebalance Planner ({activePortfolio})</h2>}>
        <div className="grid gap-3 md:grid-cols-12 items-end">
          <div className="md:col-span-6">
            <Input
              label="Target tickers (comma-separated)"
              value={tickersInput}
              onChange={(e) => setTickersInput(e.target.value)}
              className="mono uppercase"
            />
          </div>
          <div className="md:col-span-2">
            <label htmlFor="rebal-method" className="label">
              Method
            </label>
            <select
              id="rebal-method"
              value={rebalanceMethod}
              onChange={(e) => setRebalanceMethod(e.target.value as "equal" | "risk_parity")}
              className="input"
            >
              <option value="equal">Equal weight</option>
              <option value="risk_parity">Risk parity</option>
            </select>
          </div>
          <div className="md:col-span-4 flex flex-wrap gap-2">
            <Button variant="secondary" size="sm" onClick={runCorrelations} disabled={toolBusy}>
              Correlations
            </Button>
            <Button variant="secondary" size="sm" onClick={() => runRebalance(false)} disabled={toolBusy}>
              <Scale className="h-3.5 w-3.5" /> Preview plan
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() =>
                setConfirmation({
                  title: "Execute this rebalance?",
                  description:
                    "This can submit simulated buy and sell orders to the " +
                    activePortfolio +
                    " portfolio using the current rebalance plan.",
                  confirmLabel: "Validate & execute",
                  onConfirm: () => runRebalance(true),
                })
              }
              disabled={toolBusy}
            >
              Execute
            </Button>
          </div>
        </div>

        {corrMatrix && (
          <div className="mt-4 pt-4 border-t border-border">
            <h3 className="h3 mb-2">Return correlation matrix (6mo daily)</h3>
            <div className="table-responsive">
              <table className="table">
                <thead>
                  <tr>
                    <th>Ticker</th>
                    {corrMatrix.tickers.map((t) => (
                      <th key={t} className="text-right mono">
                        {t}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {corrMatrix.tickers.map((row) => (
                    <tr key={row}>
                      <td className="mono font-semibold">{row}</td>
                      {corrMatrix.tickers.map((col) => {
                        const val = corrMatrix.matrix[row]?.[col];
                        const high = val !== null && val !== undefined && row !== col && Math.abs(val) >= 0.85;
                        return (
                          <td
                            key={col}
                            className={`text-right mono tabular-nums text-xs ${
                              high ? "text-sell font-semibold" : "text-ink-secondary"
                            }`}
                          >
                            {val !== null && val !== undefined ? val.toFixed(2) : "–"}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {rebalanceResult && (
          <div className="mt-4 pt-4 border-t border-border space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="h3">Rebalance plan ({rebalanceResult.method})</span>
              <div className="flex flex-wrap gap-2 text-xs mono">
                {Object.entries(rebalanceResult.weights).map(([t, w]) => (
                  <span key={t} className="badge badge-muted">
                    {t}: {(w * 100).toFixed(1)}%
                  </span>
                ))}
              </div>
            </div>
            {rebalanceResult.plan.length === 0 ? (
              <p className="text-xs text-muted">No whole-share adjustments needed.</p>
            ) : (
              <div className="table-responsive">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Ticker</th>
                      <th>Side</th>
                      <th className="text-right">Shares</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rebalanceResult.plan.map((item, i) => (
                      <tr key={`${item.ticker}-${i}`}>
                        <td className="mono font-semibold">{item.ticker}</td>
                        <td>
                          <SignalBadge signal={item.side} />
                        </td>
                        <td className="text-right mono tabular-nums">{item.quantity}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </Card>

      {/* Order History */}
      <Card padded={false}>
        <div className="px-4 py-3 border-b border-border">
          <h2 className="h3">Order history — {activePortfolio} ({orders.length})</h2>
        </div>
        <div className="table-responsive">
          <table className="table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Ticker</th>
                <th>Side</th>
                <th>Status</th>
                <th className="text-right">Qty</th>
                <th className="text-right">Fill price</th>
                <th className="text-right">Realized P&amp;L</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>
              {orders.length === 0 ? (
                <tr>
                  <td colSpan={8} className="text-center text-muted py-8">
                    No paper orders recorded for "{activePortfolio}".
                  </td>
                </tr>
              ) : (
                orders.map((o) => {
                  const rpnl = Number(o.realized_pnl);
                  return (
                    <tr key={o.idempotency_key}>
                      <td className="mono text-xs text-muted">#{o.order_id ?? "–"}</td>
                      <td className="mono font-semibold">{o.ticker}</td>
                      <td>
                        <SignalBadge signal={o.side} />
                      </td>
                      <td>
                        <SignalBadge signal={o.status} />
                      </td>
                      <td className="text-right mono tabular-nums">{Number(o.quantity)}</td>
                      <td className="text-right mono tabular-nums">
                        ${Number(o.execution_price).toFixed(2)}
                      </td>
                      <td
                        className={`text-right mono tabular-nums ${
                          rpnl > 0 ? "text-buy" : rpnl < 0 ? "text-sell" : "text-muted"
                        }`}
                      >
                        {rpnl !== 0 ? `${rpnl >= 0 ? "+" : ""}$${rpnl.toFixed(2)}` : "–"}
                      </td>
                      <td className="text-xs text-ink-secondary max-w-xs truncate" title={o.message}>
                        {o.message}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
