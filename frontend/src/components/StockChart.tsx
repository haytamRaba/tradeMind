import React, { useId, useMemo, useState } from "react";
import type { MarketBar, MarketStreamState } from "@/types";

type SignalColor = "buy" | "sell" | "hold";
export type Timeframe = "1d" | "5d" | "1mo" | "3mo" | "6mo" | "1y" | "5y";

const SIGNAL_COLOR: Record<SignalColor, string> = {
  buy: "var(--buy)",
  sell: "var(--sell)",
  hold: "var(--ink)",
};

const TIMEFRAME_OPTIONS: { value: Timeframe; label: string }[] = [
  { value: "1d", label: "1D" },
  { value: "5d", label: "5D" },
  { value: "1mo", label: "1M" },
  { value: "3mo", label: "3M" },
  { value: "6mo", label: "6M" },
  { value: "1y", label: "1Y" },
  { value: "5y", label: "5Y" },
];

interface StockChartProps {
  bars: MarketBar[];
  signal?: SignalColor;
  height?: number;
  ticker?: string;
  timeframe?: Timeframe;
  onTimeframeChange?: (timeframe: Timeframe) => void;
  loading?: boolean;
  streamState?: MarketStreamState;
  currencyLabel?: string;
}

const VB_W = 640;
const PAD_L = 54;
const PAD_R = 14;
const PAD_T = 16;
const PAD_B = 28;

export function StockChart({
  bars,
  signal = "hold",
  height = 240,
  ticker,
  timeframe = "1mo",
  onTimeframeChange,
  loading = false,
  streamState,
  currencyLabel = "$",
}: StockChartProps) {
  const gradId = useId().replace(/:/g, "");
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  const metrics = useMemo(() => {
    if (!bars || bars.length === 0) return null;
    const closes = bars.map((b) => b.close);
    const min = Math.min(...closes);
    const max = Math.max(...closes);
    const span = max - min || max * 0.02 || 1;
    const pad = span * 0.14;
    const yMin = min - pad;
    const yMax = max + pad;
    const plotW = VB_W - PAD_L - PAD_R;
    const plotH = height - PAD_T - PAD_B;
    const n = bars.length;
    const xAt = (i: number) => PAD_L + (n > 1 ? (i / (n - 1)) * plotW : plotW / 2);
    const yAt = (v: number) => PAD_T + plotH - ((v - yMin) / (yMax - yMin)) * plotH;

    const linePath = closes
      .map((c, i) => `${i === 0 ? "M" : "L"} ${xAt(i).toFixed(2)} ${yAt(c).toFixed(2)}`)
      .join(" ");
    const areaPath = `${linePath} L ${xAt(n - 1).toFixed(2)} ${(PAD_T + plotH).toFixed(2)} L ${xAt(0).toFixed(2)} ${(PAD_T + plotH).toFixed(2)} Z`;

    const first = closes[0];
    const last = closes[n - 1];
    const pctChange = first ? ((last - first) / first) * 100 : 0;

    return { closes, yMin, yMax, plotW, plotH, xAt, yAt, linePath, areaPath, first, last, pctChange };
  }, [bars, height]);

  const activeIdx = hoverIdx !== null && bars[hoverIdx] ? hoverIdx : bars.length - 1;
  const activeBar = bars[activeIdx];

  const handlePointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    if (!metrics || bars.length === 0) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const relX = ((e.clientX - rect.left) / rect.width) * VB_W;
    const clamped = Math.max(PAD_L, Math.min(VB_W - PAD_R, relX));
    const ratio = (clamped - PAD_L) / metrics.plotW;
    const idx = Math.round(ratio * (bars.length - 1));
    setHoverIdx(Math.max(0, Math.min(bars.length - 1, idx)));
  };

  const color = metrics && metrics.pctChange >= 0 && signal === "hold"
    ? "var(--buy)"
    : metrics && metrics.pctChange < 0 && signal === "hold"
    ? "var(--sell)"
    : SIGNAL_COLOR[signal];

  const formatDate = (iso: string) => {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    if (timeframe === "1d" || timeframe === "5d") {
      return d.toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
    }
    return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: timeframe === "5y" ? "2-digit" : undefined });
  };

  return (
    <div className="w-full min-w-0">
      {/* Header row */}
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex flex-wrap items-baseline gap-2.5 min-w-0">
          {ticker && <span className="mono text-sm font-bold text-ink">{ticker}</span>}
          {streamState && (
            <span
              className={[
                "inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[10px] font-semibold",
                streamState === "live"
                  ? "border-buy/30 bg-buy-soft text-buy"
                  : "border-border bg-panel text-muted",
              ].join(" ")}
              aria-live="polite"
            >
              <span
                className={[
                  "h-1.5 w-1.5 rounded-full",
                  streamState === "live" ? "bg-buy animate-pulse" : "bg-muted",
                ].join(" ")}
              />
              {streamState === "live"
                ? "Live"
                : streamState === "connecting"
                ? "Connecting"
                : "Reconnecting"}
            </span>
          )}
          {activeBar && metrics && (
            <>
              <span className="mono text-lg font-bold tabular-nums text-ink">
                {currencyLabel}{activeBar.close.toFixed(2)}
              </span>
              <span
                className={`mono text-xs font-semibold tabular-nums ${
                  metrics.pctChange >= 0 ? "text-buy" : "text-sell"
                }`}
              >
                {metrics.pctChange >= 0 ? "+" : ""}
                {metrics.pctChange.toFixed(2)}%
              </span>
              <span className="text-[11px] text-muted mono hidden sm:inline">
                {formatDate(activeBar.timestamp)} · O {activeBar.open.toFixed(2)} · H {activeBar.high.toFixed(2)} · L {activeBar.low.toFixed(2)}
              </span>
            </>
          )}
        </div>

        {onTimeframeChange && (
          <div className="flex items-center gap-1 bg-panel p-0.5 rounded-md border border-border" role="group" aria-label="Chart timeframe">
            {TIMEFRAME_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => onTimeframeChange(opt.value)}
                disabled={loading}
                className={`px-2 py-1 text-[11px] mono font-medium rounded transition ${
                  timeframe === opt.value
                    ? "bg-paper text-ink border border-border font-semibold"
                    : "text-muted hover:text-ink border border-transparent"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        )}
      </div>

      {loading ? (
        <div
          className="w-full animate-pulse bg-panel rounded flex items-center justify-center text-xs text-muted"
          style={{ height }}
        >
          Loading market bars…
        </div>
      ) : !metrics ? (
        <div
          className="w-full border border-dashed border-border rounded flex items-center justify-center text-xs text-muted"
          style={{ height }}
        >
          No price bars available for {ticker || "this symbol"}
        </div>
      ) : (
        <div className="w-full overflow-hidden">
          <svg
            viewBox={`0 0 ${VB_W} ${height}`}
            className="w-full h-auto block select-none touch-none"
            role="img"
            aria-label={`${ticker ?? "Price"} chart: ${currencyLabel}${metrics.last.toFixed(2)}`}
            onPointerMove={handlePointerMove}
            onPointerLeave={() => setHoverIdx(null)}
          >
            <defs>
              <linearGradient id={gradId} x1="0" x2="0" y1="0" y2="1">
                <stop offset="0%" stopColor={color} stopOpacity={0.14} />
                <stop offset="100%" stopColor={color} stopOpacity={0.01} />
              </linearGradient>
            </defs>

            {/* Gridlines & Y labels */}
            {[metrics.yMin, (metrics.yMin + metrics.yMax) / 2, metrics.yMax].map((v, i) => {
              const yy = metrics.yAt(v);
              return (
                <g key={i}>
                  <line
                    x1={PAD_L}
                    x2={VB_W - PAD_R}
                    y1={yy}
                    y2={yy}
                    stroke="var(--border)"
                    strokeDasharray="3 3"
                    strokeWidth={1}
                  />
                  <text
                    x={PAD_L - 8}
                    y={yy + 3.5}
                    fill="var(--muted)"
                    fontSize={10}
                    fontFamily='"IBM Plex Mono", monospace'
                    textAnchor="end"
                  >
                    {v.toFixed(v >= 1000 ? 0 : 2)}
                  </text>
                </g>
              );
            })}

            {/* Area & Line */}
            <path d={metrics.areaPath} fill={`url(#${gradId})`} />
            <path d={metrics.linePath} fill="none" stroke={color} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />

            {/* Crosshair / Active dot */}
            {activeBar && (
              <g>
                {hoverIdx !== null && (
                  <line
                    x1={metrics.xAt(activeIdx)}
                    x2={metrics.xAt(activeIdx)}
                    y1={PAD_T}
                    y2={PAD_T + metrics.plotH}
                    stroke="var(--border-focus)"
                    strokeDasharray="2 2"
                    strokeWidth={1}
                  />
                )}
                <circle
                  cx={metrics.xAt(activeIdx)}
                  cy={metrics.yAt(activeBar.close)}
                  r={4}
                  fill={color}
                  stroke="var(--paper)"
                  strokeWidth={2}
                />
              </g>
            )}

            {/* X-axis dates */}
            <text
              x={PAD_L}
              y={height - 8}
              fill="var(--muted)"
              fontSize={10}
              fontFamily='"IBM Plex Mono", monospace'
              textAnchor="start"
            >
              {formatDate(bars[0].timestamp)}
            </text>
            {bars.length > 2 && (
              <text
                x={PAD_L + metrics.plotW / 2}
                y={height - 8}
                fill="var(--muted)"
                fontSize={10}
                fontFamily='"IBM Plex Mono", monospace'
                textAnchor="middle"
              >
                {formatDate(bars[Math.floor(bars.length / 2)].timestamp)}
              </text>
            )}
            <text
              x={VB_W - PAD_R}
              y={height - 8}
              fill="var(--muted)"
              fontSize={10}
              fontFamily='"IBM Plex Mono", monospace'
              textAnchor="end"
            >
              {formatDate(bars[bars.length - 1].timestamp)}
            </text>
          </svg>
        </div>
      )}
    </div>
  );
}
