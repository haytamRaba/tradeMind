import { useState } from "react";
import { Play, SlidersHorizontal } from "lucide-react";
import { api } from "@/services/api";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Input } from "@/components/Input";
import { SectionHeader } from "@/components/SectionHeader";
import { StatCard } from "@/components/StatCard";
import { TickerSelector } from "@/components/TickerSelector";
import type { BacktestResponse, OptimizationResponse } from "@/types";

const STRATEGIES = [
  "consensus",
  "moving_average",
  "rsi_mean_reversion",
  "macd_momentum",
  "trend_following",
  "bollinger_bands",
  "volume_weighted",
];

function EquityCurveSVG({ points }: { points: BacktestResponse["equity_curve"] }) {
  if (!points.length) return null;
  const W = 640;
  const H = 210;
  const padL = 58;
  const padR = 14;
  const padT = 14;
  const padB = 24;
  const equities = points.map((p) => p.equity);
  const min = Math.min(...equities);
  const max = Math.max(...equities);
  const span = max - min || 1;
  const yMin = min - span * 0.1;
  const yMax = max + span * 0.1;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;
  const xAt = (i: number) => padL + (points.length > 1 ? (i / (points.length - 1)) * plotW : plotW / 2);
  const yAt = (v: number) => padT + plotH - ((v - yMin) / (yMax - yMin)) * plotH;
  const path = equities.map((v, i) => `${i === 0 ? "M" : "L"} ${xAt(i).toFixed(1)} ${yAt(v).toFixed(1)}`).join(" ");
  const isUp = equities[equities.length - 1] >= equities[0];
  const color = isUp ? "var(--buy)" : "var(--sell)";

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-auto block" role="img" aria-label="Backtest equity curve">
      {[yMin, (yMin + yMax) / 2, yMax].map((v, i) => (
        <g key={i}>
          <line x1={padL} x2={W - padR} y1={yAt(v)} y2={yAt(v)} stroke="var(--border)" strokeDasharray="3 3" />
          <text
            x={padL - 8}
            y={yAt(v) + 3.5}
            fontSize={10}
            fill="var(--muted)"
            fontFamily='"IBM Plex Mono", monospace'
            textAnchor="end"
          >
            ${Math.round(v).toLocaleString()}
          </text>
        </g>
      ))}
      <path d={path} fill="none" stroke={color} strokeWidth={2} />
      <text x={padL} y={H - 6} fontSize={10} fill="var(--muted)" fontFamily='"IBM Plex Mono", monospace'>
        {points[0].timestamp.slice(0, 10)}
      </text>
      <text x={W - padR} y={H - 6} fontSize={10} fill="var(--muted)" fontFamily='"IBM Plex Mono", monospace' textAnchor="end">
        {points[points.length - 1].timestamp.slice(0, 10)}
      </text>
    </svg>
  );
}

export function Backtests() {
  const [ticker, setTicker] = useState("MSFT");
  const [strategy, setStrategy] = useState("consensus");
  const [period, setPeriod] = useState("1y");
  const [initialCash, setInitialCash] = useState("100000");
  const [riskPerTrade, setRiskPerTrade] = useState("0.01");
  const [optMethod, setOptMethod] = useState<"moving_average" | "rsi">("moving_average");
  const [result, setResult] = useState<BacktestResponse | null>(null);
  const [optimization, setOptimization] = useState<OptimizationResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const runBacktest = async () => {
    setBusy(true);
    setError("");
    try {
      const res = await api.runBacktest(ticker, {
        period,
        strategy,
        initial_cash: Number(initialCash) || 100_000,
        risk_per_trade: Number(riskPerTrade) || 0.01,
        max_position_pct: 0.1,
      });
      setResult(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Backtest failed");
    } finally {
      setBusy(false);
    }
  };

  const runOptimize = async () => {
    setBusy(true);
    setError("");
    try {
      const res = await api.optimizeStrategy(ticker, {
        method: optMethod,
        period: period === "6mo" ? "1y" : period,
        initial_cash: Number(initialCash) || 100_000,
      });
      setOptimization(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Optimization failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Backtesting & Parameter Optimizer"
        subtitle="Event-driven causal strategy simulation and parameter grid search."
      />

      <Card>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6 items-end">
          <div className="lg:col-span-2">
            <TickerSelector value={ticker} onChange={setTicker} />
          </div>
          <div>
            <label htmlFor="bt-strategy" className="label">Strategy</label>
            <select
              id="bt-strategy"
              value={strategy}
              onChange={(e) => setStrategy(e.target.value)}
              className="input"
            >
              {STRATEGIES.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="bt-period" className="label">Period</label>
            <select
              id="bt-period"
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              className="input"
            >
              {["6mo", "1y", "2y", "5y"].map((p) => (
                <option key={p} value={p}>{p}</option>
              ))}
            </select>
          </div>
          <Input
            label="Initial cash"
            type="number"
            value={initialCash}
            onChange={(e) => setInitialCash(e.target.value)}
          />
          <Input
            label="Risk / trade"
            type="number"
            step="0.005"
            min="0.001"
            max="0.5"
            value={riskPerTrade}
            onChange={(e) => setRiskPerTrade(e.target.value)}
          />
        </div>

        <div className="mt-4 pt-3 border-t border-border flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="primary" onClick={runBacktest} disabled={busy || !ticker}>
              <Play className="h-3.5 w-3.5" />
              {busy ? "Simulating…" : "Run backtest"}
            </Button>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Optimization method"
              value={optMethod}
              onChange={(e) => setOptMethod(e.target.value as "moving_average" | "rsi")}
              className="input w-auto text-xs"
            >
              <option value="moving_average">Optimize Moving Average</option>
              <option value="rsi">Optimize RSI</option>
            </select>
            <Button variant="secondary" size="sm" onClick={runOptimize} disabled={busy || !ticker}>
              <SlidersHorizontal className="h-3.5 w-3.5" /> Grid optimize
            </Button>
          </div>
        </div>
        {error && <p className="mt-3 text-xs text-sell">{error}</p>}
      </Card>

      {result && (
        <>
          <div className="grid gap-3 grid-cols-1 min-[420px]:grid-cols-2 lg:grid-cols-4">
            <StatCard
              title="Total return"
              value={`${result.total_return_pct >= 0 ? "+" : ""}${result.total_return_pct.toFixed(2)}%`}
              change={`Buy & Hold: ${result.buy_and_hold_return_pct.toFixed(2)}%`}
              changeVariant={result.total_return_pct >= result.buy_and_hold_return_pct ? "buy" : "sell"}
            />
            <StatCard
              title="Final equity"
              value={`$${result.final_equity.toLocaleString(undefined, { minimumFractionDigits: 2 })}`}
              subtitle={`Ann. ${result.annualized_return_pct.toFixed(2)}%`}
            />
            <StatCard
              title="Max drawdown"
              value={`-${result.max_drawdown_pct.toFixed(2)}%`}
              subtitle={`Sharpe: ${result.sharpe_ratio !== null ? result.sharpe_ratio.toFixed(2) : "–"}`}
            />
            <StatCard
              title="Trades / Win rate"
              value={`${result.total_trades} (${result.win_rate_pct.toFixed(0)}%)`}
              subtitle={`PF: ${result.profit_factor !== null ? result.profit_factor.toFixed(2) : "–"} · Exp ${result.exposure_pct.toFixed(1)}%`}
            />
          </div>

          <Card header={<h2 className="h3">Equity Curve — {result.ticker} ({result.strategy})</h2>}>
            <EquityCurveSVG points={result.equity_curve} />
          </Card>

          <Card padded={false}>
            <div className="px-4 py-3 border-b border-border">
              <h2 className="h3">Completed trades ({result.trades.length})</h2>
            </div>
            <div className="table-responsive">
              <table className="table">
                <thead>
                  <tr>
                    <th>Entry</th>
                    <th>Exit</th>
                    <th className="text-right">Qty</th>
                    <th className="text-right">Entry $</th>
                    <th className="text-right">Exit $</th>
                    <th className="text-right">Return</th>
                    <th className="text-right">P&amp;L</th>
                    <th>Exit reason</th>
                  </tr>
                </thead>
                <tbody>
                  {result.trades.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="text-center text-muted py-6">
                        No completed round-trip trades in this window.
                      </td>
                    </tr>
                  ) : (
                    result.trades.map((tr, i) => (
                      <tr key={i}>
                        <td className="mono text-xs">{tr.entry_time.slice(0, 10)}</td>
                        <td className="mono text-xs">{tr.exit_time.slice(0, 10)}</td>
                        <td className="text-right mono tabular-nums">{tr.quantity}</td>
                        <td className="text-right mono tabular-nums">${tr.entry_price.toFixed(2)}</td>
                        <td className="text-right mono tabular-nums">${tr.exit_price.toFixed(2)}</td>
                        <td className={`text-right mono tabular-nums ${tr.return_pct >= 0 ? "text-buy" : "text-sell"}`}>
                          {tr.return_pct >= 0 ? "+" : ""}{tr.return_pct.toFixed(2)}%
                        </td>
                        <td className={`text-right mono tabular-nums ${tr.pnl >= 0 ? "text-buy" : "text-sell"}`}>
                          {tr.pnl >= 0 ? "+" : ""}${tr.pnl.toFixed(2)}
                        </td>
                        <td className="text-xs text-ink-secondary">{tr.exit_reason}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}

      {optimization && (
        <Card padded={false}>
          <div className="px-4 py-3 border-b border-border flex items-center justify-between">
            <h2 className="h3">
              Parameter Optimization — {optimization.ticker} ({optimization.method}, {optimization.evaluated} evaluated)
            </h2>
          </div>
          <div className="table-responsive">
            <table className="table">
              <thead>
                <tr>
                  <th>Parameters</th>
                  <th className="text-right">Total return</th>
                  <th className="text-right">Max DD</th>
                  <th className="text-right">Sharpe</th>
                  <th className="text-right">Win rate</th>
                  <th className="text-right">Trades</th>
                </tr>
              </thead>
              <tbody>
                {optimization.results.map((c, i) => (
                  <tr key={i}>
                    <td className="mono text-xs">{JSON.stringify(c.parameters)}</td>
                    <td className={`text-right mono tabular-nums ${c.total_return_pct >= 0 ? "text-buy" : "text-sell"}`}>
                      {c.total_return_pct >= 0 ? "+" : ""}{c.total_return_pct.toFixed(2)}%
                    </td>
                    <td className="text-right mono tabular-nums">-{c.max_drawdown_pct.toFixed(2)}%</td>
                    <td className="text-right mono tabular-nums">
                      {c.sharpe_ratio !== null ? c.sharpe_ratio.toFixed(2) : "–"}
                    </td>
                    <td className="text-right mono tabular-nums">{c.win_rate_pct.toFixed(0)}%</td>
                    <td className="text-right mono tabular-nums">{c.total_trades}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
