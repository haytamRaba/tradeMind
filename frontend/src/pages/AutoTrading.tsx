import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Shield } from "lucide-react";
import { api } from "@/services/api";
import { SignalBadge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Input } from "@/components/Input";
import { SectionHeader } from "@/components/SectionHeader";
import type { AutoTraderDecision, AutoTraderStatus } from "@/types";

export function AutoTrading() {
  const [confirmation, setConfirmation] = useState<{
    title: string;
    description: string;
    confirmLabel: string;
    onConfirm: () => void | Promise<void>;
  } | null>(null);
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
      const tickers = Array.from(
        new Set(
          watchlist
            .split(",")
            .map((ticker) => ticker.trim().toUpperCase())
            .filter(Boolean)
        )
      );
      const dailyTradeLimit = Number(maxDailyTrades);
      const cooldown = Number(cooldownMinutes);
      const positionLimit = Number(maxPositions);

      if (tickers.length === 0 || tickers.length > 25) {
        setMessage({ text: "Enter between 1 and 25 unique ticker symbols.", isError: true });
        return;
      }
      if (tickers.some((ticker) => !/^[A-Z0-9.^=-]{1,12}$/.test(ticker))) {
        setMessage({ text: "Ticker symbols can use letters, numbers, dots, hyphens, ^, or = (up to 12 characters).", isError: true });
        return;
      }
      if (!Number.isInteger(dailyTradeLimit) || dailyTradeLimit < 1 || dailyTradeLimit > 1000) {
        setMessage({ text: "Maximum daily trades must be a whole number from 1 to 1000.", isError: true });
        return;
      }
      if (!Number.isInteger(cooldown) || cooldown < 0 || cooldown > 10080) {
        setMessage({ text: "Cooldown must be a whole number from 0 to 10080 minutes.", isError: true });
        return;
      }
      if (!Number.isInteger(positionLimit) || positionLimit < 1 || positionLimit > 1000) {
        setMessage({ text: "Maximum positions must be a whole number from 1 to 1000.", isError: true });
        return;
      }

      const save = async () => {
        setSaving(true);
        setMessage(null);
        try {
          const updated = await api.autoConfigure({
          watchlist: tickers,
          dry_run: dryRun,
          kill_switch: killSwitch,
          max_daily_trades: dailyTradeLimit,
          cooldown_minutes: cooldown,
          max_positions: positionLimit,
          });
          syncFromStatus(updated);
          setMessage({ text: "Configuration saved." });
        } catch (err: unknown) {
          setMessage({ text: err instanceof Error ? err.message : "Config failed", isError: true });
        } finally {
          setSaving(false);
        }
      };

      const clearsKillSwitch = Boolean(status?.kill_switch && !killSwitch);
      if (!dryRun || clearsKillSwitch) {
        setConfirmation({
          title: clearsKillSwitch ? "Save settings and clear the kill switch?" : "Save live execution settings?",
          description: [
            !dryRun
              ? "Dry run is off. A later auto-trading cycle may submit simulated paper orders when its rules allow them."
              : "",
            clearsKillSwitch
              ? "Clearing the kill switch allows the auto-trader to place paper orders again when enabled."
              : "",
          ]
            .filter(Boolean)
            .join(" "),
          confirmLabel: "Validate settings",
          onConfirm: save,
        });
      } else {
        await save();
      }
    },
    [watchlist, dryRun, killSwitch, maxDailyTrades, cooldownMinutes, maxPositions, status, syncFromStatus]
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

  const performStatusAction = async (
    request: () => Promise<AutoTraderStatus>,
    successMessage: string
  ) => {
    setMessage(null);
    try {
      syncFromStatus(await request());
      setMessage({ text: successMessage });
    } catch (err: unknown) {
      setMessage({ text: err instanceof Error ? err.message : "Could not update auto-trading status.", isError: true });
    }
  };

  const requestEnable = () => {
    setConfirmation({
      title: "Enable auto-trading?",
      description:
        "The service can evaluate its watchlist and submit simulated paper orders during configured cycles.",
      confirmLabel: "Validate & enable",
      onConfirm: () => performStatusAction(api.autoEnable, "Auto-trading enabled."),
    });
  };

  const requestKillSwitchChange = () => {
    if (status?.kill_switch) {
      setConfirmation({
        title: "Clear the kill switch?",
        description:
          "Clearing this guard allows the auto-trader to place paper orders again when enabled.",
        confirmLabel: "Validate & clear",
        onConfirm: () => performStatusAction(() => api.autoKillSwitch(false), "Kill switch cleared."),
      });
      return;
    }
    void performStatusAction(() => api.autoKillSwitch(true), "Kill switch enabled.");
  };

  const requestCycle = () => {
    setConfirmation({
      title: "Run an auto-trading cycle?",
      description:
        status?.dry_run ?? dryRun
          ? "This evaluates every configured ticker in dry-run mode and records decisions without submitting orders."
          : "This evaluates the watchlist and may submit simulated paper orders under the configured risk controls.",
      confirmLabel: "Validate & run cycle",
      onConfirm: runCycle,
    });
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Auto Trading"
        subtitle="Automated paper execution with kill switch, cooldowns, dry-run mode, and daily limits."
        actions={
          <Button variant="primary" size="sm" onClick={requestCycle} disabled={running}>
            <RefreshCw className={`h-3.5 w-3.5 ${running ? "animate-spin" : ""}`} />
            {running ? "Running cycle…" : "Run analysis cycle"}
          </Button>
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
                onClick={requestEnable}
                disabled={Boolean(status?.enabled)}
              >
                Enable
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void performStatusAction(api.autoDisable, "Auto-trading disabled.")}
                disabled={!status?.enabled}
              >
                Disable
              </Button>
              <Button
                variant="danger"
                size="sm"
                onClick={requestKillSwitchChange}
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
                  max={1000}
                  step={1}
                  required
                  value={maxDailyTrades}
                  onChange={(e) => setMaxDailyTrades(e.target.value)}
                />
                <Input
                  label="Cooldown (min)"
                  type="number"
                  min={0}
                  max={10080}
                  step={1}
                  required
                  value={cooldownMinutes}
                  onChange={(e) => setCooldownMinutes(e.target.value)}
                />
                <Input
                  label="Max positions"
                  type="number"
                  min={1}
                  max={1000}
                  step={1}
                  required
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
