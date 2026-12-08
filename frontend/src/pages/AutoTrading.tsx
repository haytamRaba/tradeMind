import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Shield } from "lucide-react";
import { api } from "@/services/api";
import { SignalBadge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Input } from "@/components/Input";
import { SectionHeader } from "@/components/SectionHeader";
import type { AutoTraderDecision, AutoTraderStatus } from "@/types";

export function AutoTrading() {
  const [status, setStatus] = useState<AutoTraderStatus | null>(null);
  const [decisions, setDecisions] = useState<AutoTraderDecision[]>([]);
  const [watchlist, setWatchlist] = useState("MSFT, AAPL, NVDA");
  const [dryRun, setDryRun] = useState(true);
  const [killSwitch, setKillSwitch] = useState(false);
  const [maxDailyTrades, setMaxDailyTrades] = useState("5");
  const [cooldownMinutes, setCooldownMinutes] = useState("60");
  const [maxPositions, setMaxPositions] = useState("10");
  const [saving, setSaving] = useState(false);
  const [running, setRunning] = useState(false);
  const [message, setMessage] = useState<{ text: string; isError?: boolean } | null>(null);

  const syncFromStatus = useCallback((s: AutoTraderStatus) => {
    setStatus(s);
    setWatchlist(s.watchlist.join(", "));
    setDryRun(s.dry_run);
    setKillSwitch(s.kill_switch);
    setMaxDailyTrades(String(s.max_daily_trades));
    setCooldownMinutes(String(s.cooldown_minutes ?? 60));
    setMaxPositions(String(s.max_positions));
  }, []);

  useEffect(() => {
    const ctrl = new AbortController();
    Promise.all([
      api.autoStatus(ctrl.signal),
      api.autoDecisions(50, ctrl.signal).catch(() => []),
    ])
      .then(([s, d]) => {
        syncFromStatus(s);
        setDecisions(d);
      })
      .catch(() => {});
    return () => ctrl.abort();
  }, [syncFromStatus]);

  const applyConfig = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      setSaving(true);
      setMessage(null);
      try {
        const updated = await api.autoConfigure({
          watchlist: watchlist
            .split(",")
            .map((t) => t.trim().toUpperCase())
            .filter(Boolean),
          dry_run: dryRun,
          kill_switch: killSwitch,
          max_daily_trades: Math.max(1, parseInt(maxDailyTrades, 10) || 5),
          cooldown_minutes: Math.max(0, parseInt(cooldownMinutes, 10) || 60),
          max_positions: Math.max(1, parseInt(maxPositions, 10) || 10),
        });
        syncFromStatus(updated);
        setMessage({ text: "Configuration saved." });
      } catch (err: unknown) {
        setMessage({ text: err instanceof Error ? err.message : "Config failed", isError: true });
      } finally {
        setSaving(false);
      }
    },
    [watchlist, dryRun, killSwitch, maxDailyTrades, cooldownMinutes, maxPositions, syncFromStatus]
  );

  const runCycle = useCallback(async () => {
    setRunning(true);
    setMessage(null);
    try {
      const res = await api.autoRunCycle();
      setDecisions((prev) => [...res.decisions, ...prev].slice(0, 50));
      const freshStatus = await api.autoStatus();
      syncFromStatus(freshStatus);
      setMessage({ text: `Cycle complete — ${res.decisions.length} decision(s) evaluated.` });
    } catch (err: unknown) {
      setMessage({ text: err instanceof Error ? err.message : "Cycle failed", isError: true });
    } finally {
      setRunning(false);
    }
  }, [syncFromStatus]);

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Auto Trading"
        subtitle="Automated paper execution with kill switch, cooldowns, dry-run mode, and daily limits."
        actions={
          <Button variant="primary" size="sm" onClick={runCycle} disabled={running}>
            <RefreshCw className={`h-3.5 w-3.5 ${running ? "animate-spin" : ""}`} />
            {running ? "Running cycle…" : "Run analysis cycle"}
          </Button>
        }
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

      <div className="grid gap-4 lg:grid-cols-12">
        {/* Left column: Status & Configuration */}
        <div className="lg:col-span-5 space-y-4">
          <Card header={<h2 className="h3">Guard Status</h2>}>
            <div className="flex flex-wrap items-center gap-2 mb-4">
              <span className={`badge ${status?.enabled ? "badge-buy" : "badge-muted"}`}>
                {status?.enabled ? "Enabled" : "Disabled"}
              </span>
              {status?.dry_run && <span className="badge badge-hold">Dry run</span>}
              {status?.kill_switch && (
                <span className="badge badge-sell">
                  <Shield className="h-3 w-3" /> Kill switch active
                </span>
              )}
              <span className="mono text-xs text-muted ml-auto tabular-nums">
                {status?.daily_trade_count ?? 0} / {status?.max_daily_trades ?? 5} trades today
              </span>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => api.autoEnable().then(syncFromStatus).catch(() => {})}
                disabled={Boolean(status?.enabled)}
              >
                Enable
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => api.autoDisable().then(syncFromStatus).catch(() => {})}
                disabled={!status?.enabled}
              >
                Disable
              </Button>
              <Button
                variant="danger"
                size="sm"
                onClick={() => api.autoKillSwitch(!status?.kill_switch).then(syncFromStatus).catch(() => {})}
              >
                {status?.kill_switch ? "Clear kill" : "Kill switch"}
              </Button>
            </div>
          </Card>

          <Card header={<h2 className="h3">Parameters &amp; Safety Limits</h2>}>
            <form onSubmit={applyConfig} className="space-y-3.5">
              <Input
                label="Watchlist (comma-separated)"
                value={watchlist}
                onChange={(e) => setWatchlist(e.target.value)}
                placeholder="MSFT, AAPL, NVDA"
                className="mono uppercase"
              />

              <div className="grid grid-cols-1 min-[420px]:grid-cols-3 gap-3">
                <Input
                  label="Max daily trades"
                  type="number"
                  min={1}
                  value={maxDailyTrades}
                  onChange={(e) => setMaxDailyTrades(e.target.value)}
                />
                <Input
                  label="Cooldown (min)"
                  type="number"
                  min={0}
                  value={cooldownMinutes}
                  onChange={(e) => setCooldownMinutes(e.target.value)}
                />
                <Input
                  label="Max positions"
                  type="number"
                  min={1}
                  value={maxPositions}
                  onChange={(e) => setMaxPositions(e.target.value)}
                />
              </div>

              <div className="flex flex-wrap gap-4 pt-1">
                <label className="flex items-center gap-2 cursor-pointer text-xs text-ink">
                  <span className="switch">
                    <input
                      type="checkbox"
                      checked={dryRun}
                      onChange={(e) => setDryRun(e.target.checked)}
                    />
                  </span>
                  Dry run (simulate only)
                </label>

                <label className="flex items-center gap-2 cursor-pointer text-xs text-ink">
                  <span className="switch">
                    <input
                      type="checkbox"
                      checked={killSwitch}
                      onChange={(e) => setKillSwitch(e.target.checked)}
                    />
                  </span>
                  Kill switch
                </label>
              </div>

              <Button type="submit" variant="primary" className="w-full" disabled={saving}>
                {saving ? "Saving…" : "Save configuration"}
              </Button>
            </form>
          </Card>
        </div>

        {/* Right column: Audit Trail */}
        <Card padded={false} className="lg:col-span-7">
          <div className="px-4 py-3 border-b border-border flex items-center justify-between">
            <h2 className="h3">Decision audit trail ({decisions.length})</h2>
          </div>
          <div className="table-responsive">
            <table className="table">
              <thead>
                <tr>
                  <th>Ticker</th>
                  <th>Action</th>
                  <th>Signal</th>
                  <th className="text-right">Conf</th>
                  <th>Reason</th>
                  <th className="text-right">Mode</th>
                </tr>
              </thead>
              <tbody>
                {decisions.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="text-center text-muted py-10">
                      No decisions recorded yet. Click "Run analysis cycle" to evaluate the watchlist.
                    </td>
                  </tr>
                ) : (
                  decisions.map((d, i) => (
                    <tr key={`${d.ticker}-${i}`}>
                      <td className="mono font-semibold">{d.ticker}</td>
                      <td>
                        <SignalBadge signal={d.action} />
                      </td>
                      <td className="mono text-xs text-muted">{d.signal}</td>
                      <td className="text-right mono tabular-nums text-muted">
                        {(d.confidence * 100).toFixed(0)}%
                      </td>
                      <td className="text-xs text-ink-secondary">{d.reason}</td>
                      <td className="text-right text-xs">
                        {d.executed ? (
                          <span className="text-buy font-medium">Order #{d.order_id}</span>
                        ) : d.dry_run ? (
                          <span className="text-hold">Dry run</span>
                        ) : (
                          <span className="text-muted">Skipped</span>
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
    </div>
  );
}
