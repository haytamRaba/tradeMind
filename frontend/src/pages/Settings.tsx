import { useCallback, useEffect, useState } from "react";
import {
  ArrowRight,
  Bot,
  Building2,
  Check,
  Database,
  KeyRound,
  Lightbulb,
  MessageSquareText,
  Newspaper,
  RefreshCw,
  Scale,
  SlidersHorizontal,
  Sparkles,
  type LucideIcon,
} from "lucide-react";
import { api } from "@/services/api";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Input } from "@/components/Input";
import { SectionHeader } from "@/components/SectionHeader";
import type { Page, SymbolSyncResponse, SystemStatus } from "@/types";

const AGENT_NAMES_STORAGE_KEY = "trademind_agent_names";

const agents: {
  id: string;
  name: string;
  role: string;
  description: string;
  actions: string[];
  page: Page;
  pageLabel: string;
  icon: LucideIcon;
}[] = [
  {
    id: "research",
    name: "Research Agent",
    role: "Market research",
    description: "Builds a ticker research report from market history and deterministic strategy signals.",
    actions: ["Generate a research report for a ticker", "Review the signal and supporting market evidence"],
    page: "analysis",
    pageLabel: "Open Analysis",
    icon: Sparkles,
  },
  {
    id: "trading",
    name: "Trading Agent",
    role: "Paper trading",
    description: "Turns research signals into simulated orders, subject to portfolio risk controls.",
    actions: ["Execute a paper trade from a research signal", "Review holdings and order history", "Monitor protective exits"],
    page: "portfolios",
    pageLabel: "Open Portfolios & Risk",
    icon: Scale,
  },
  {
    id: "rationale",
    name: "Rationale Agent",
    role: "Signal explanation",
    description: "Explains the thesis, key factors, risks, and conditions that would invalidate a signal.",
    actions: ["Read the investment thesis", "Review risks and invalidation conditions"],
    page: "analysis",
    pageLabel: "Open Analysis",
    icon: Lightbulb,
  },
  {
    id: "debate",
    name: "Debate Agent",
    role: "Bull, bear & risk review",
    description: "Presents bull, bear, and risk cases, then summarizes them without changing the underlying signal.",
    actions: ["Compare bull and bear arguments", "Review risk flags and the judge summary"],
    page: "analysis",
    pageLabel: "Open Analysis",
    icon: MessageSquareText,
  },
  {
    id: "news",
    name: "News Sentiment Agent",
    role: "Headline sentiment",
    description: "Scores recent headlines for a ticker and summarizes positive, neutral, and negative coverage.",
    actions: ["Fetch recent headlines for a ticker", "Review sentiment scores and headline summaries"],
    page: "analysis",
    pageLabel: "Open Analysis",
    icon: Newspaper,
  },
  {
    id: "fundamentals",
    name: "Fundamental Analysis Agent",
    role: "Company fundamentals",
    description: "Scores available company metrics and calls out missing data, strengths, and weaknesses.",
    actions: ["Review a company fundamentals score", "Inspect strengths, weaknesses, and missing metrics"],
    page: "analysis",
    pageLabel: "Open Analysis",
    icon: Building2,
  },
  {
    id: "auto-trader",
    name: "Auto-Trader",
    role: "Watchlist automation",
    description: "Runs analysis cycles over a watchlist and can simulate trades under configurable guardrails.",
    actions: ["Configure the watchlist and trading limits", "Run a cycle and review its decisions", "Use dry-run and kill-switch controls"],
    page: "auto-trading",
    pageLabel: "Open Auto Trading",
    icon: SlidersHorizontal,
  },
];

function readAgentNames(): Record<string, string> {
  const defaults = Object.fromEntries(agents.map((agent) => [agent.id, agent.name]));
  try {
    const stored = window.localStorage.getItem(AGENT_NAMES_STORAGE_KEY);
    if (!stored) return defaults;
    const parsed: unknown = JSON.parse(stored);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return defaults;
    return Object.fromEntries(
      agents.map((agent) => {
        const candidate = (parsed as Record<string, unknown>)[agent.id];
        return [agent.id, typeof candidate === "string" && candidate.trim() ? candidate.trim() : agent.name];
      })
    );
  } catch {
    return defaults;
  }
}

export function Settings({
  modelApiKey,
  setModelApiKey,
  onNavigate,
  guideEnabled,
  onGuideEnabledChange,
  onReplayGuide,
}: {
  modelApiKey: string;
  setModelApiKey: (key: string) => void;
  onNavigate: (page: Page) => void;
  guideEnabled: boolean;
  onGuideEnabledChange: (enabled: boolean) => void;
  onReplayGuide: () => void;
}) {
  const [inputKey, setInputKey] = useState(modelApiKey);
  const [saved, setSaved] = useState(false);
  const [sys, setSys] = useState<SystemStatus | null>(null);
  const [syncRes, setSyncRes] = useState<SymbolSyncResponse | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [agentNames, setAgentNames] = useState<Record<string, string>>(readAgentNames);
  const [savedAgent, setSavedAgent] = useState<string | null>(null);
  const [agentNameError, setAgentNameError] = useState<string | null>(null);

  useEffect(() => {
    setInputKey(modelApiKey);
  }, [modelApiKey]);

  const loadStatus = useCallback(() => {
    api.systemStatus().then(setSys).catch(() => setSys(null));
  }, []);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    setModelApiKey(inputKey);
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

  const saveAgentName = (agentId: string) => {
    const agent = agents.find((item) => item.id === agentId);
    const name = agentNames[agentId]?.trim();
    if (!agent || !name) {
      setAgentNameError("Enter a name before saving.");
      return;
    }

    const updatedNames = { ...agentNames, [agentId]: name.slice(0, 32) };
    try {
      window.localStorage.setItem(AGENT_NAMES_STORAGE_KEY, JSON.stringify(updatedNames));
      setAgentNames(updatedNames);
      setSavedAgent(agentId);
      setAgentNameError(null);
      window.setTimeout(() => setSavedAgent((current) => (current === agentId ? null : current)), 1800);
    } catch {
      setAgentNameError("Could not save names in this browser.");
    }
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Configurations"
        subtitle="Configure model access and review planned third-party connections."
        actions={
          <Button variant="secondary" size="sm" onClick={loadStatus}>
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh status
          </Button>
        }
      />

      <Card header={<h2 className="h2">Platform guide</h2>}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="flex items-start gap-3">
            <input type="checkbox" className="mt-1 h-4 w-4 accent-buy" checked={guideEnabled} onChange={(event) => onGuideEnabledChange(event.target.checked)} />
            <span><span className="block text-sm font-semibold">Enable guided overview</span>
              <span className="mt-1 block text-xs text-ink-secondary">Show the walkthrough on a first visit or start it when enabled. This preference is saved in this browser.</span></span>
          </label>
          <Button variant="secondary" size="sm" onClick={onReplayGuide}>Replay guide</Button>
        </div>
      </Card>

      <Card
        header={(
          <div>
            <h2 className="h2">Third-party configurations</h2>
            <p className="mt-1 text-xs text-ink-secondary">Only model access is active in this phase. Other connections are visible as planned categories.</p>
          </div>
        )}
      >
        <div className="grid gap-3 xl:grid-cols-2">
          <div className="rounded-md border border-buy/30 bg-buy-soft/30 p-4">
            <div className="flex items-start justify-between gap-3">
              <div><span className="label">Models · Active</span><h3 className="mt-1 text-sm font-semibold">OpenAI model access</h3></div>
              <span className="badge badge-buy">Active</span>
            </div>
            <p className="mt-2 text-xs leading-relaxed text-ink-secondary">Your key enables model-assisted research and teacher explanations. It is kept in this browser and sent to the backend for model requests; without it, deterministic research still works.</p>
            <form onSubmit={handleSave} className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-end">
              <Input label="Model API key" type="password" autoComplete="off" value={inputKey} onChange={(event) => setInputKey(event.target.value)} placeholder="Enter your OpenAI API key" className="flex-1" />
              <Button type="submit" variant="primary"><KeyRound className="h-3.5 w-3.5" />Save key</Button>
            </form>
            {saved && <p className="mt-2 text-xs text-buy">Model key saved in this browser.</p>}
            <p className="mt-2 text-[10px] text-muted">Use this only with a backend you trust. HTTPS is required when sending the key over a network.</p>
          </div>

          {[
            { title: "Notifications", services: "Telegram · Slack", description: "Message delivery, alerts, and scheduled portfolio reports." },
            { title: "Communities", services: "Discord", description: "Community servers and discussion integrations." },
            { title: "Bots", services: "External trading bots", description: "Connectors for third-party bot platforms. Demo trading remains available in the Demo Trading Lab." },
            { title: "Other platforms", services: "Brokers · data providers · exports", description: "Future integrations for market data, brokerage, and portfolio tools." },
          ].map((item) => (
            <div key={item.title} className="rounded-md border border-border bg-panel p-4">
              <div className="flex items-start justify-between gap-3">
                <div><span className="label">Integrations</span><h3 className="mt-1 text-sm font-semibold">{item.title}</h3></div>
                <span className="badge badge-muted">Coming soon</span>
              </div>
              <p className="mt-1 text-xs font-medium text-ink-secondary">{item.services}</p>
              <p className="mt-2 text-xs leading-relaxed text-muted">{item.description}</p>
            </div>
          ))}
        </div>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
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

      <Card
        header={
          <div className="flex items-start justify-between gap-3">
            <div>
              <h2 className="h3 flex items-center gap-2">
                <Bot className="h-4 w-4 text-buy" />
                Agent workspace
              </h2>
              <p className="mt-1 text-xs text-ink-secondary">
                Hover or focus an agent to see its available actions. Custom names are saved in this browser.
              </p>
            </div>
            <span className="badge badge-muted shrink-0">{agents.length} agents</span>
          </div>
        }
      >
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {agents.map((agent) => {
            const Icon = agent.icon;
            return (
              <article
                key={agent.id}
                className="relative min-w-0 rounded-md border border-border bg-paper p-3 transition hover:border-border-focus hover:bg-panel-hover focus-within:z-20 hover:z-20"
              >
                <div className="group/action relative">
                  <button
                    type="button"
                    className="flex w-full items-start gap-3 text-left focus-visible:rounded"
                    aria-describedby={"agent-actions-" + agent.id}
                    aria-label={"Show actions for " + (agentNames[agent.id] || agent.name)}
                  >
                    <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-border bg-panel text-ink-secondary">
                      <Icon className="h-4 w-4" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold text-ink">
                        {agentNames[agent.id] || agent.name}
                      </span>
                      <span className="mt-0.5 block text-[11px] text-muted">{agent.role}</span>
                    </span>
                    <span className="shrink-0 rounded border border-border px-1.5 py-0.5 text-[10px] font-medium text-muted">
                      Actions
                    </span>
                  </button>

                  <div
                    id={"agent-actions-" + agent.id}
                    className="invisible absolute left-0 top-[calc(100%+0.4rem)] z-30 w-[min(22rem,calc(100vw-3rem))] translate-y-1 rounded-md border border-border bg-paper p-3 opacity-0 shadow-xl transition duration-150 group-hover/action:visible group-hover/action:translate-y-0 group-hover/action:opacity-100 group-focus-within/action:visible group-focus-within/action:translate-y-0 group-focus-within/action:opacity-100"
                    role="region"
                    aria-label={(agentNames[agent.id] || agent.name) + " available actions"}
                  >
                    <div className="text-xs font-semibold text-ink">Available actions</div>
                    <p className="mt-1 text-[11px] leading-relaxed text-ink-secondary">{agent.description}</p>
                    <ul className="mt-2 space-y-1.5">
                      {agent.actions.map((action) => (
                        <li key={action} className="flex items-start gap-2 text-xs text-ink-secondary">
                          <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-buy" />
                          <span>{action}</span>
                        </li>
                      ))}
                    </ul>
                    <Button
                      variant="secondary"
                      size="sm"
                      className="mt-3 w-full"
                      onClick={() => onNavigate(agent.page)}
                    >
                      {agent.pageLabel}
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>

                <form
                  className="mt-3 flex items-end gap-2 border-t border-border pt-3"
                  onSubmit={(event) => {
                    event.preventDefault();
                    saveAgentName(agent.id);
                  }}
                >
                  <Input
                    aria-label={"Name for " + agent.name}
                    value={agentNames[agent.id] || agent.name}
                    maxLength={32}
                    onChange={(event) =>
                      setAgentNames((current) => ({ ...current, [agent.id]: event.target.value }))
                    }
                    className="py-1.5 text-xs"
                  />
                  <Button type="submit" variant="secondary" size="sm" aria-label={"Save name for " + agent.name}>
                    {savedAgent === agent.id ? <Check className="h-3.5 w-3.5 text-buy" /> : "Save"}
                  </Button>
                </form>
              </article>
            );
          })}
        </div>
        {agentNameError && <p className="mt-3 text-xs text-sell">{agentNameError}</p>}
      </Card>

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
