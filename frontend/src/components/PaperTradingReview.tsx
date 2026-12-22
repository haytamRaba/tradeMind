import { useEffect, useState } from "react";
import { ClipboardList, RefreshCw } from "lucide-react";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { api } from "@/services/api";
import type { PaperOrder, PaperPerformance } from "@/types";

interface Props {
  portfolio: string;
  refreshToken?: string;
}

export function PaperTradingReview({ portfolio, refreshToken }: Props) {
  const [performance, setPerformance] = useState<PaperPerformance | null>(null);
  const [orders, setOrders] = useState<PaperOrder[]>([]);
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!portfolio) return;
    const controller = new AbortController();
    setLoading(true);
    setError("");
    Promise.all([
      api.paperPerformance(portfolio, controller.signal),
      api.orders(portfolio, 20, controller.signal),
    ]).then(([report, ledger]) => {
      setPerformance(report);
      setOrders(ledger);
    }).catch((err: unknown) => {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "Could not load paper review");
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [portfolio, refreshToken, revision]);

  const amount = (value: number) => `${new Intl.NumberFormat(undefined, {
    maximumFractionDigits: 2, minimumFractionDigits: 2,
  }).format(Number(value))} ${performance?.currency === "MAD" ? "DH" : performance?.currency ?? ""}`;
  const points = performance ? [performance.starting_cash, ...performance.realized_curve.map((p) => Number(p.equity))] : [];
  const low = Math.min(...points);
  const range = Math.max(...points) - low || 1;
  const line = points.map((value, index) =>
    `${8 + index * 284 / Math.max(1, points.length - 1)},${72 - (value - low) * 60 / range}`
  ).join(" ");

  return (
    <Card header={<div className="flex items-center justify-between gap-3">
      <h2 className="h3 flex items-center gap-2"><ClipboardList className="h-4 w-4" />Paper trading review</h2>
      <Button variant="secondary" size="sm" disabled={loading} onClick={() => setRevision((n) => n + 1)}>
        <RefreshCw className="h-3.5 w-3.5" />Refresh
      </Button>
    </div>}>
      {error && <p role="alert" className="text-xs text-sell">{error}</p>}
      {!performance && loading && <p className="text-xs text-muted">Loading review…</p>}
      {performance && <>
        {performance.valuation_warnings.map((warning) =>
          <p key={warning} className="mb-2 rounded border border-hold/30 bg-hold-soft p-2 text-xs text-ink">{warning}. Equity may be stale.</p>
        )}
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ["Total return", `${Number(performance.total_return_pct).toFixed(2)}%`],
            ["Realized P/L", amount(performance.realized_pnl)],
            ["Open P/L", amount(performance.unrealized_pnl)],
            ["Execution fees", amount(performance.fees)],
            ["Winning sales", performance.win_rate_pct == null ? "—" : `${Number(performance.win_rate_pct).toFixed(1)}%`],
            ["Profit factor", performance.profit_factor == null ? "—" : Number(performance.profit_factor).toFixed(2)],
            ["Realized drawdown", `${Number(performance.realized_max_drawdown_pct).toFixed(2)}%`],
            ["Rejected orders", String(performance.rejected_orders)],
          ].map(([label, value]) => <div className="panel p-2.5" key={label}>
            <span className="label">{label}</span><p className="mono mt-1 font-semibold">{value}</p>
          </div>)}
        </div>
        <div className="mt-4 panel p-3">
          <h3 className="text-xs font-semibold">Realized equity by closing sale</h3>
          <svg viewBox="0 0 300 80" className="mt-2 h-20 w-full" role="img" aria-label="Realized equity after each closing sale">
            <polyline points={line} fill="none" stroke="currentColor" strokeWidth="2" className="text-buy" />
          </svg>
          <p className="text-[10px] text-muted">Excludes open position gains and losses. Each point represents a sale.</p>
        </div>
        <h3 className="mt-4 text-sm font-semibold">Recent orders</h3>
        {orders.length ? <div className="mt-2 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-muted"><tr>{["Instrument", "Side", "Quantity", "Price", "Fee", "Result"].map((label) => <th className="p-2" key={label}>{label}</th>)}</tr></thead>
            <tbody>{orders.map((order) => <tr key={order.order_id ?? order.idempotency_key} className="border-t border-border">
              <td className="p-2 mono">{order.ticker}</td><td className="p-2">{order.side}</td>
              <td className="p-2">{Number(order.quantity)}</td><td className="p-2">{amount(order.execution_price)}</td>
              <td className="p-2">{amount(order.fee ?? 0)}</td>
              <td className="p-2" title={order.message}>{order.status}</td>
            </tr>)}</tbody>
          </table>
        </div> : <p className="mt-2 text-xs text-muted">No paper orders yet.</p>}
      </>}
    </Card>
  );
}
