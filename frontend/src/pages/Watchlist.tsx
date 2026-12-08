import { useCallback, useEffect, useState } from "react";
import { ArrowUpRight, Play, X } from "lucide-react";
import { api } from "@/services/api";
import { SignalBadge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { SectionHeader } from "@/components/SectionHeader";
import { TickerSelector } from "@/components/TickerSelector";
import type { Page, ScanItem } from "@/types";

const STORAGE_KEY = "trademind_watchlist";
const DEFAULT_TICKERS = ["MSFT", "AAPL", "NVDA", "TSLA", "AMZN", "GOOGL", "META", "AMD"];

const PRESETS: { label: string; tickers: string[] }[] = [
  { label: "Mega-Cap Tech", tickers: ["MSFT", "AAPL", "NVDA", "AMZN", "GOOGL", "META"] },
  { label: "Semiconductors", tickers: ["NVDA", "AMD", "AVGO", "INTC", "QCOM", "TSM"] },
  { label: "Index ETFs", tickers: ["SPY", "QQQ", "IWM", "DIA", "TLT", "GLD"] },
];

export function Watchlist({ onInspectTicker }: { onInspectTicker: (page: Page, ticker: string) => void }) {
  const [tickers, setTickers] = useState<string[]>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (Array.isArray(parsed) && parsed.length > 0) return parsed;
      }
    } catch {
      // ignore storage errors
    }
    return DEFAULT_TICKERS;
  });
  const [selectorValue, setSelectorValue] = useState("");
  const [results, setResults] = useState<ScanItem[]>([]);
  const [filter, setFilter] = useState<"ALL" | "BUY" | "HOLD" | "SELL">("ALL");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(tickers));
    } catch {
      // ignore
    }
  }, [tickers]);

  const addTicker = useCallback((symbol: string) => {
    const clean = symbol.toUpperCase().trim();
    if (!clean) return;
    setTickers((prev) => (prev.includes(clean) ? prev : [...prev, clean]));
    setSelectorValue("");
  }, []);

  const removeTicker = (symbol: string) => {
    setTickers((prev) => prev.filter((t) => t !== symbol));
  };

  const runScan = useCallback(async () => {
    if (tickers.length === 0) {
      setError("Add at least one ticker before scanning.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const res = await api.scan(tickers.join(","));
      setResults(res.results);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Watchlist scan failed");
    } finally {
      setLoading(false);
    }
  }, [tickers]);

  const filtered = filter === "ALL" ? results : results.filter((r) => r.signal === filter);

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Watchlist Scanner"
        subtitle="Score your watchlist across technical, fundamental, sentiment, macro, ML, and order-flow methods."
        actions={
          <Button variant="primary" size="sm" onClick={runScan} disabled={loading || tickers.length === 0}>
            <Play className="h-3.5 w-3.5" />
            {loading ? `Scanning ${tickers.length}…` : `Scan (${tickers.length})`}
          </Button>
        }
      />

      <Card>
        <div className="grid gap-4 md:grid-cols-12 items-end">
          <div className="md:col-span-5">
            <TickerSelector
              label="Add symbol"
              value={selectorValue}
              onChange={addTicker}
              placeholder="Search and press Enter…"
            />
          </div>
          <div className="md:col-span-7 flex flex-wrap items-center gap-2">
            <span className="text-[11px] uppercase tracking-wider text-muted font-semibold mr-1">
              Presets:
            </span>
            {PRESETS.map((p) => (
              <Button
                key={p.label}
                variant="secondary"
                size="sm"
                onClick={() => setTickers(p.tickers)}
              >
                {p.label}
              </Button>
            ))}
          </div>
        </div>

        <div className="mt-4 pt-3 border-t border-border flex flex-wrap gap-1.5">
          {tickers.length === 0 ? (
            <span className="text-xs text-muted">Watchlist is empty.</span>
          ) : (
            tickers.map((t) => (
              <span
                key={t}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border border-border bg-panel text-xs mono font-medium text-ink"
              >
                <button
                  type="button"
                  onClick={() => onInspectTicker("analysis", t)}
                  className="hover:text-buy"
                  title={`Analyze ${t}`}
                >
                  {t}
                </button>
                <button
                  type="button"
                  onClick={() => removeTicker(t)}
                  className="text-muted hover:text-sell"
                  aria-label={`Remove ${t}`}
                >
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))
          )}
        </div>

        {error && <p className="mt-3 text-xs text-sell">{error}</p>}
      </Card>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-1.5" role="group" aria-label="Filter signals">
          {(["ALL", "BUY", "HOLD", "SELL"] as const).map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => setFilter(f)}
              className={`px-3 py-1 rounded-md text-xs mono border transition ${
                filter === f
                  ? "bg-ink text-paper border-ink font-semibold"
                  : "bg-paper border-border text-ink-secondary hover:bg-panel-hover"
              }`}
            >
              {f}
            </button>
          ))}
        </div>
        <span className="text-xs text-muted">Click any row to open full analysis &amp; trade execution</span>
      </div>

      <Card padded={false}>
        <div className="px-4 py-3 border-b border-border flex items-center justify-between">
          <h2 className="h3">Ranked signals ({filtered.length})</h2>
        </div>
        <div className="table-responsive">
          <table className="table">
            <thead>
              <tr>
                <th>Ticker</th>
                <th>Ensemble</th>
                <th className="text-right">Confidence</th>
                <th className="text-right">Score</th>
                <th className="text-right">Inspect</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={5} className="text-center text-muted py-8">
                    Running multi-method analysis across {tickers.length} tickers…
                  </td>
                </tr>
              ) : filtered.length === 0 ? (
                <tr>
                  <td colSpan={5} className="text-center text-muted py-8">
                    {results.length === 0
                      ? 'Click "Scan" above to evaluate your watchlist.'
                      : `No tickers matched the "${filter}" filter.`}
                  </td>
                </tr>
              ) : (
                filtered.map((r) => (
                  <tr
                    key={r.ticker}
                    onClick={() => onInspectTicker("analysis", r.ticker)}
                    className="cursor-pointer"
                  >
                    <td className="mono font-semibold">{r.ticker}</td>
                    <td>
                      <SignalBadge signal={r.signal} />
                    </td>
                    <td className="text-right mono tabular-nums text-ink-secondary">
                      {(r.confidence * 100).toFixed(0)}%
                    </td>
                    <td
                      className={`text-right mono tabular-nums font-medium ${
                        r.score > 0 ? "text-buy" : r.score < 0 ? "text-sell" : "text-muted"
                      }`}
                    >
                      {r.score >= 0 ? "+" : ""}
                      {r.score.toFixed(3)}
                    </td>
                    <td className="text-right">
                      <span className="inline-flex items-center gap-1 text-xs text-buy font-medium">
                        Analyze <ArrowUpRight className="h-3.5 w-3.5" />
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
