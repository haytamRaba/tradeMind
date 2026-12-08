import { useCallback, useEffect, useRef, useState } from "react";
import { Check, Radio, RefreshCw, Square } from "lucide-react";
import { api, wsUrl } from "@/services/api";
import { SignalBadge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Input } from "@/components/Input";
import { SectionHeader } from "@/components/SectionHeader";
import type { AlertItem } from "@/types";

interface StreamBar {
  ticker: string;
  close?: number;
  volume?: number;
  timestamp?: string;
  error?: string | null;
}

export function Alerts({ onAlertsChanged }: { onAlertsChanged: () => void }) {
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [filter, setFilter] = useState<"all" | "unack" | "ack">("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Live WebSocket feed
  const [streamTickers, setStreamTickers] = useState("MSFT, AAPL, NVDA");
  const [streaming, setStreaming] = useState(false);
  const [streamStatus, setStreamStatus] = useState("Disconnected");
  const [liveBars, setLiveBars] = useState<StreamBar[]>([]);
  const wsRef = useRef<WebSocket | null>(null);

  const loadAlerts = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        const ackParam = filter === "unack" ? false : filter === "ack" ? true : undefined;
        const rows = await api.alerts(ackParam, 100, signal);
        setAlerts(rows);
      } catch (err: unknown) {
        if ((err as { name?: string })?.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load alerts");
      } finally {
        setLoading(false);
      }
    },
    [filter]
  );

  useEffect(() => {
    const ctrl = new AbortController();
    loadAlerts(ctrl.signal);
    return () => ctrl.abort();
  }, [loadAlerts]);

  useEffect(() => {
    return () => {
      wsRef.current?.close();
    };
  }, []);

  const acknowledge = async (id: number) => {
    try {
      const updated = await api.acknowledgeAlert(id);
      setAlerts((prev) => prev.map((a) => (a.id === id ? updated : a)));
      onAlertsChanged();
    } catch {
      // ignore
    }
  };

  const toggleStream = () => {
    if (streaming && wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
      setStreaming(false);
      setStreamStatus("Disconnected");
      return;
    }

    const clean = streamTickers
      .split(",")
      .map((s) => s.trim().toUpperCase())
      .filter(Boolean)
      .join(",");
    if (!clean) return;

    const url = wsUrl("/api/v1/ws/market-data", { tickers: clean, interval_seconds: 5 });
    setStreamStatus("Connecting…");
    const ws = new WebSocket(url);
    wsRef.current = ws;
    setStreaming(true);

    ws.onopen = () => setStreamStatus("Connected (5s ticks)");
    ws.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        if (payload.type === "market_data" && Array.isArray(payload.bars)) {
          setLiveBars(payload.bars);
          setStreamStatus(`Last tick ${new Date(payload.sent_at).toLocaleTimeString()}`);
        } else if (payload.type === "error") {
          setStreamStatus(`Error: ${payload.message}`);
        }
      } catch {
        // ignore parse errors
      }
    };
    ws.onerror = () => setStreamStatus("WebSocket error (check API key in Settings)");
    ws.onclose = (ev) => {
      setStreaming(false);
      setStreamStatus(ev.reason ? `Closed: ${ev.reason}` : "Disconnected");
      wsRef.current = null;
    };
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Alerts & Live Stream"
        subtitle="Persisted trading/risk alerts and real-time WebSocket market feed."
        actions={
          <Button variant="secondary" size="sm" onClick={() => loadAlerts()}>
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh alerts
          </Button>
        }
      />

      {/* Live WebSocket Market Feed */}
      <Card header={<h2 className="h3">WebSocket Market Stream</h2>}>
        <div className="flex flex-col sm:flex-row gap-3 sm:items-end">
          <div className="flex-1">
            <Input
              label="Stream tickers"
              value={streamTickers}
              onChange={(e) => setStreamTickers(e.target.value)}
              disabled={streaming}
              className="mono uppercase"
            />
          </div>
          <Button variant={streaming ? "danger" : "primary"} onClick={toggleStream}>
            {streaming ? <Square className="h-3.5 w-3.5" /> : <Radio className="h-3.5 w-3.5" />}
            {streaming ? "Stop stream" : "Start live stream"}
          </Button>
        </div>
        <p className="mt-2 text-xs text-muted mono">{streamStatus}</p>

        {liveBars.length > 0 && (
          <div className="mt-3 grid gap-2 grid-cols-1 min-[420px]:grid-cols-2 md:grid-cols-4">
            {liveBars.map((b) => (
              <div key={b.ticker} className="panel p-3">
                <div className="flex items-center justify-between">
                  <span className="mono font-bold text-sm">{b.ticker}</span>
                  <span className="mono text-sm font-semibold tabular-nums">
                    {b.close !== undefined ? `$${b.close.toFixed(2)}` : "–"}
                  </span>
                </div>
                <div className="text-[11px] text-muted mt-1 truncate">
                  {b.error ? b.error : `Vol ${b.volume?.toLocaleString() ?? 0}`}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Persisted Alerts */}
      <Card padded={false}>
        <div className="px-4 py-3 border-b border-border flex flex-wrap items-center justify-between gap-2">
          <h2 className="h3">Alert history ({alerts.length})</h2>
          <div className="flex items-center gap-1">
            {(
              [
                ["all", "All"],
                ["unack", "Unacknowledged"],
                ["ack", "Acknowledged"],
              ] as const
            ).map(([val, label]) => (
              <button
                key={val}
                type="button"
                onClick={() => setFilter(val)}
                className={`px-2.5 py-1 text-xs rounded-md border ${
                  filter === val
                    ? "bg-ink text-paper border-ink font-medium"
                    : "bg-paper text-ink-secondary border-border hover:bg-panel-hover"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        {error && <p className="p-4 text-xs text-sell">{error}</p>}

        <div className="table-responsive">
          <table className="table">
            <thead>
              <tr>
                <th>Severity</th>
                <th>Category</th>
                <th>Ticker</th>
                <th>Message</th>
                <th>Created</th>
                <th className="text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={6} className="text-center text-muted py-6">
                    Loading alerts…
                  </td>
                </tr>
              ) : alerts.length === 0 ? (
                <tr>
                  <td colSpan={6} className="text-center text-muted py-8">
                    No alerts match this filter.
                  </td>
                </tr>
              ) : (
                alerts.map((a) => (
                  <tr key={a.id}>
                    <td>
                      <SignalBadge signal={a.severity} />
                    </td>
                    <td className="mono text-xs text-ink-secondary">{a.category}</td>
                    <td className="mono font-semibold">{a.ticker ?? "–"}</td>
                    <td className="text-xs text-ink">{a.message}</td>
                    <td className="mono text-xs text-muted whitespace-nowrap">
                      {a.created_at ? new Date(a.created_at).toLocaleString() : "–"}
                    </td>
                    <td className="text-right">
                      {a.acknowledged ? (
                        <span className="text-xs text-muted">Acknowledged</span>
                      ) : (
                        <Button variant="secondary" size="sm" onClick={() => acknowledge(a.id)}>
                          <Check className="h-3 w-3" /> Ack
                        </Button>
                      )}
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
