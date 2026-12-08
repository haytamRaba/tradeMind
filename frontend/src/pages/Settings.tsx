import { useCallback, useEffect, useState } from "react";
import { Database, KeyRound, RefreshCw } from "lucide-react";
import { api } from "@/services/api";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Input } from "@/components/Input";
import { SectionHeader } from "@/components/SectionHeader";
import type { SymbolSyncResponse, SystemStatus } from "@/types";

export function Settings({
  apiKey,
  setApiKey,
}: {
  apiKey: string;
  setApiKey: (key: string) => void;
}) {
  const [inputKey, setInputKey] = useState(apiKey);
  const [saved, setSaved] = useState(false);
  const [sys, setSys] = useState<SystemStatus | null>(null);
  const [syncRes, setSyncRes] = useState<SymbolSyncResponse | null>(null);
  const [syncing, setSyncing] = useState(false);

  useEffect(() => {
    setInputKey(apiKey);
  }, [apiKey]);

  const loadStatus = useCallback(() => {
    api.systemStatus().then(setSys).catch(() => setSys(null));
  }, []);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    setApiKey(inputKey);
    setSaved(true);
    setTimeout(() => setSaved(false), 2500);
  };

  const handleSyncSymbols = async () => {
    setSyncing(true);
    try {
      const res = await api.syncSymbols();
      setSyncRes(res);
    } finally {
      setSyncing(false);
    }
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Settings & System Diagnostics"
        subtitle="Configure client API credentials, inspect backend health, and sync symbol catalog."
        actions={
          <Button variant="secondary" size="sm" onClick={loadStatus}>
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh status
          </Button>
        }
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <Card header={<h2 className="h3">Backend API Key</h2>}>
          <p className="text-xs sm:text-sm text-ink-secondary mb-4">
            Forwarded as <code className="mono">X-API-Key</code> on HTTP requests and{" "}
            <code className="mono">?api_key=</code> on WebSocket streams. Stored only in{" "}
            <code className="mono">localStorage</code>.
          </p>
          <form onSubmit={handleSave} className="space-y-3">
            <Input
              label="API key"
              type="password"
              value={inputKey}
              onChange={(e) => setInputKey(e.target.value)}
              placeholder="Enter backend API_KEY…"
            />
            <Button type="submit" variant="primary" className="w-full">
              <KeyRound className="h-3.5 w-3.5" />
              Save API key
            </Button>
          </form>
          {saved && <p className="mt-2 text-xs text-buy">API key saved locally.</p>}
        </Card>

        <Card header={<h2 className="h3">Symbol Catalog &amp; Integrations</h2>}>
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-2">
              <div className="panel p-3">
                <div className="text-[10px] uppercase text-muted">Database</div>
                <div className="mono font-semibold mt-0.5 capitalize">{sys?.database ?? "unknown"}</div>
              </div>
              <div className="panel p-3">
                <div className="text-[10px] uppercase text-muted">WS / API Auth</div>
                <div className="mono font-semibold mt-0.5">
                  {sys ? (sys.auth_required ? "Enabled" : "Open") : "–"}
                </div>
              </div>
              <div className="panel p-3">
                <div className="text-[10px] uppercase text-muted">OpenAI Narration</div>
                <div className="mono font-semibold mt-0.5">
                  {sys ? (sys.openai_configured ? "Configured" : "Deterministic only") : "–"}
                </div>
              </div>
              <div className="panel p-3">
                <div className="text-[10px] uppercase text-muted">Telegram Bot</div>
                <div className="mono font-semibold mt-0.5">
                  {sys ? (sys.telegram_configured ? "Configured" : "Not set") : "–"}
                </div>
              </div>
            </div>

            <div className="pt-2 border-t border-border flex flex-wrap items-center justify-between gap-2">
              <span className="text-ink-secondary">Seed bundled 255+ US equities &amp; ETFs</span>
              <Button variant="secondary" size="sm" onClick={handleSyncSymbols} disabled={syncing}>
                <Database className="h-3.5 w-3.5" />
                {syncing ? "Syncing…" : "Sync catalog"}
              </Button>
            </div>
            {syncRes && (
              <p className="text-xs text-buy mono">
                Inserted {syncRes.inserted} new symbol(s). Total in database: {syncRes.total}.
              </p>
            )}
          </div>
        </Card>
      </div>

      {sys?.risk_limits && (
        <Card header={<h2 className="h3">Active Paper Risk Guardrails (from backend .env)</h2>}>
          <div className="grid gap-2 grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 text-xs">
            <div className="panel p-2.5">
              <div className="text-[10px] uppercase text-muted">Risk / trade</div>
              <div className="mono font-semibold mt-0.5">
                {(sys.risk_limits.max_risk_per_trade_pct * 100).toFixed(1)}%
              </div>
            </div>
            <div className="panel p-2.5">
              <div className="text-[10px] uppercase text-muted">Max position</div>
              <div className="mono font-semibold mt-0.5">
                {(sys.risk_limits.max_position_pct * 100).toFixed(1)}%
              </div>
            </div>
            <div className="panel p-2.5">
              <div className="text-[10px] uppercase text-muted">Max exposure</div>
              <div className="mono font-semibold mt-0.5">
                {(sys.risk_limits.max_portfolio_exposure_pct * 100).toFixed(1)}%
              </div>
            </div>
            <div className="panel p-2.5">
              <div className="text-[10px] uppercase text-muted">Daily loss cap</div>
              <div className="mono font-semibold mt-0.5">
                {(sys.risk_limits.max_daily_loss_pct * 100).toFixed(1)}%
              </div>
            </div>
            <div className="panel p-2.5">
              <div className="text-[10px] uppercase text-muted">Max positions</div>
              <div className="mono font-semibold mt-0.5">{sys.risk_limits.max_open_positions}</div>
            </div>
            <div className="panel p-2.5">
              <div className="text-[10px] uppercase text-muted">Max correlation</div>
              <div className="mono font-semibold mt-0.5">{sys.risk_limits.max_correlation.toFixed(2)}</div>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
