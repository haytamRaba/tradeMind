import { useEffect, useRef, useState } from "react";
import {
  Activity, ArrowLeft, ArrowRight, Bot, Check, CheckCircle2, ClipboardCheck,
  Clock3, Play, RotateCcw, Search, ShieldCheck, SlidersHorizontal,
} from "lucide-react";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { TickerSelector } from "@/components/TickerSelector";
import type { api } from "@/services/api";
import type { DemoAccount, DemoAgentResult, DemoPolicy } from "@/types";

type Payload = Parameters<typeof api.processDemoRequest>[1];
type Profile = NonNullable<Payload["strategy_profile"]>;
type Agent = "research" | "teacher" | "trading";

interface Props {
  ticker: string;
  setTicker: (value: string) => void;
  requestText: string;
  setRequestText: (value: string) => void;
  policy: DemoPolicy;
  account: DemoAccount | null;
  savePolicy: (value: DemoPolicy) => void;
  onRun: (payload: Payload) => Promise<DemoAgentResult | null>;
  createRequestId: () => string;
}

const steps = [
  { title: "Research", icon: Search },
  { title: "Algorithm", icon: SlidersHorizontal },
  { title: "Agent", icon: Bot },
  { title: "Review", icon: ClipboardCheck },
  { title: "Result", icon: CheckCircle2 },
];

const profiles: { id: Profile; title: string; description: string }[] = [
  { id: "consensus", title: "Consensus", description: "Combines all six technical strategies." },
  { id: "trend", title: "Trend following", description: "Uses moving averages, MACD, trend and volume." },
  { id: "reversion", title: "Mean reversion", description: "Compares RSI and Bollinger Bands." },
];

const agents: { id: Agent; title: string; description: string }[] = [
  { id: "research", title: "Research agent", description: "Produce analysis only. No order is submitted." },
  { id: "teacher", title: "Teacher agent", description: "Explain the evidence and wait for your validation." },
  { id: "trading", title: "Trading agent", description: "Prepare a paper action for your final approval." },
];

function duration(ms: number): string {
  const seconds = Math.max(0, Math.floor(ms / 1000));
  return seconds < 60 ? `${seconds}s` : `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
}

function money(value: number): string {
  return `${value.toLocaleString("fr-MA", { maximumFractionDigits: 2 })} DH`;
}

export function TradingWorkflow({ ticker, setTicker, requestText, setRequestText, policy, account, savePolicy, onRun, createRequestId }: Props) {
  const [step, setStep] = useState(0);
  const [profile, setProfile] = useState<Profile>("consensus");
  const [agent, setAgent] = useState<Agent>("teacher");
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [plan, setPlan] = useState<Payload | null>(null);
  const [result, setResult] = useState<DemoAgentResult | null>(null);
  const [times, setTimes] = useState<number[]>([]);
  const [elapsed, setElapsed] = useState(0);
  const [message, setMessage] = useState("");
  const [validationError, setValidationError] = useState("");
  const started = useRef(Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setElapsed(Date.now() - started.current), 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!message) return;
    const timer = window.setTimeout(() => setMessage(""), 3200);
    return () => window.clearTimeout(timer);
  }, [message]);

  const advance = (next: number) => {
    setTimes((current) => {
      const updated = [...current];
      updated[step] = Date.now() - started.current;
      return updated;
    });
    setMessage(`${steps[step].title} complete`);
    started.current = Date.now();
    setElapsed(0);
    setStep(next);
    setValidationError("");
  };

  const back = () => {
    started.current = Date.now();
    setElapsed(0);
    setStep((current) => Math.max(0, current - 1));
    setValidationError("");
  };

  const research = async () => {
    if (!ticker.trim() || !requestText.trim()) {
      setValidationError("Choose a ticker and enter a research request.");
      return;
    }
    const payload: Payload = {
      ticker: ticker.trim(), request: requestText.trim(), request_id: createRequestId(),
      mode: "teacher", active: false, validated: false, policy: { ...policy }, strategy_profile: profile, agent_role: agent,
    };
    setBusy(true);
    setValidationError("");
    const next = await onRun(payload);
    setBusy(false);
    if (!next) {
      setValidationError("Research could not finish. Review the message below and try again.");
      return;
    }
    setPlan(payload);
    setResult(next);
    advance(3);
  };

  const execute = async () => {
    if (!plan || !result || (result.signal !== "BUY" && result.signal !== "SELL")) return;
    setBusy(true);
    const next = await onRun({
      ...plan, validated: true, expected_signal: result.signal, reference_price_usd: result.price_usd,
    });
    setBusy(false);
    setConfirm(false);
    if (!next) {
      setValidationError("The action was not completed. Refresh the research before trying again.");
      return;
    }
    setResult(next);
    advance(4);
  };

  const reset = () => {
    setStep(0);
    setTimes([]);
    setResult(null);
    setPlan(null);
    setMessage("");
    setValidationError("");
    started.current = Date.now();
    setElapsed(0);
  };

  const canTrade = Boolean(result && (result.signal === "BUY" || result.signal === "SELL"));
  const requiresAction = agent !== "research" && canTrade;
  const stop = result?.analysis.proposed_stop_loss ? result.analysis.proposed_stop_loss * (result.quote_to_mad_rate ?? result.usd_mad_rate) : null;
  const target = result?.analysis.proposed_take_profit ? result.analysis.proposed_take_profit * (result.quote_to_mad_rate ?? result.usd_mad_rate) : null;
  const position = account?.positions.find((item) => item.ticker === result?.ticker);
  const price = result?.price_mad ?? 0;
  const riskPerShare = stop && price > stop ? price - stop : 0;
  const estimatedShares = result?.signal === "SELL" ? Math.floor(position?.quantity ?? 0)
    : account && plan && price > 0 && riskPerShare > 0 ? Math.max(0, Math.floor(Math.min(
      account.equity * plan.policy.risk_per_trade_pct / riskPerShare,
      (account.equity * plan.policy.max_position_pct - (position?.market_value ?? 0)) / price,
      (account.equity * plan.policy.max_portfolio_exposure_pct - account.market_exposure) / price,
      account.cash / price
    ))) : 0;
  const actionAvailable = requiresAction && estimatedShares > 0;

  return (
    <Card className="relative" header={<div className="flex items-center justify-between gap-3">
      <div><h2 className="h3">Trade workflow</h2><p className="mt-1 text-xs text-ink-secondary">Research, review risk and validate a simulated action.</p></div>
      <button type="button" title="Restart workflow" aria-label="Restart workflow" className="panel p-2 text-ink-secondary" onClick={reset} disabled={busy}><RotateCcw size={15} /></button>
    </div>}>
      <div className="mb-5 overflow-x-auto">
        <ol className="flex min-w-[420px] items-center rounded-2xl border border-border bg-panel p-2 shadow-sm">
          {steps.map(({ title, icon: Icon }, index) => <li key={title} className="flex flex-1 items-center">
            <div className="flex min-w-0 flex-1 flex-col items-center gap-1">
              <span className={`flex h-8 w-8 items-center justify-center rounded-full ${index < step ? "bg-buy-soft text-buy" : index === step ? "bg-ink text-paper" : "bg-paper text-muted"}`}>
                {index < step ? <Check size={16} /> : <Icon size={16} />}
              </span>
              <span className={`text-[11px] ${index === step ? "font-semibold text-ink" : "text-ink-secondary"}`}>{title}</span>
              {times[index] !== undefined && index < step && <span className="text-[10px] text-muted">{duration(times[index])}</span>}
            </div>
            {index < steps.length - 1 && <span className={`mb-4 h-px w-4 shrink-0 sm:w-8 ${index < step ? "bg-buy" : "bg-border"}`} />}
          </li>)}
        </ol>
      </div>
      <div className="mb-3 flex items-center justify-between gap-2">
        <span className="label">Step {step + 1} of {steps.length}</span>
        <span className="inline-flex items-center gap-1 text-xs text-muted"><Clock3 size={13} />{busy ? "Processing" : "Time in step"} {duration(elapsed)}</span>
      </div>
      {step === 0 && <div className="space-y-3">
        <div className="flex items-center gap-2"><Search size={17} /><h3 className="h3">Define the research</h3></div>
        <div className="grid gap-3 sm:grid-cols-2">
          <TickerSelector value={ticker} onChange={setTicker} />
          <label className="space-y-1 text-xs text-ink-secondary"><span>History period</span><select className="input w-full" value={policy.research_period} onChange={(e) => savePolicy({ ...policy, research_period: e.target.value as DemoPolicy["research_period"] })}>
            <option value="1mo">1 month</option><option value="3mo">3 months</option><option value="6mo">6 months</option><option value="1y">1 year</option>
          </select></label>
        </div>
        <label className="block space-y-1 text-xs text-ink-secondary"><span>Research question</span><textarea className="input min-h-20 w-full" maxLength={1000} value={requestText} onChange={(e) => setRequestText(e.target.value)} /></label>
      </div>}
      {step === 1 && <div className="space-y-3"><h3 className="h3">Choose an algorithm</h3>
        <div className="grid gap-2 sm:grid-cols-3">{profiles.map((item) => <button key={item.id} type="button" aria-pressed={profile === item.id} onClick={() => setProfile(item.id)} className={`rounded-lg border p-3 text-left ${profile === item.id ? "border-ink bg-panel" : "border-border"}`}>
          <span className="text-sm font-semibold">{item.title}</span><p className="mt-1 text-xs text-ink-secondary">{item.description}</p>
        </button>)}</div>
      </div>}
      {step === 2 && <div className="space-y-3"><h3 className="h3">Choose an agent</h3>
        <div className="grid gap-2 sm:grid-cols-3">{agents.map((item) => <button key={item.id} type="button" aria-pressed={agent === item.id} onClick={() => setAgent(item.id)} className={`rounded-lg border p-3 text-left ${agent === item.id ? "border-ink bg-panel" : "border-border"}`}>
          <span className="text-sm font-semibold">{item.title}</span><p className="mt-1 text-xs text-ink-secondary">{item.description}</p>
        </button>)}</div>
      </div>}
      {step === 3 && result && <div className="space-y-3">
        <div className="flex items-center gap-2"><ShieldCheck size={18} /><h3 className="h3">Review the proposed action</h3></div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {[
            ["Signal", result.signal], ["Reference price", money(result.price_mad)],
            ["Risk per trade", `${(plan?.policy.risk_per_trade_pct ?? 0) * 100}%`],
            ["Max position", `${(plan?.policy.max_position_pct ?? 0) * 100}%`],
            ["Stop loss", stop ? money(stop) : "—"],
            ["Take profit", target ? money(target) : "—"],
            ["Estimated shares", String(estimatedShares)],
            ["Estimated value", money(estimatedShares * price)],
          ].map(([label, value]) => <div key={label} className="panel p-3"><span className="label">{label}</span><p className="mono mt-1 font-semibold">{value}</p></div>)}
        </div>
        <p className="rounded border border-border bg-panel p-3 text-xs leading-relaxed text-ink-secondary">{result.review.summary}</p>
        <p className="text-xs text-muted">The server rechecks the signal, price and portfolio limits before any simulated order. A price move above 1% requires a new review.</p>
        {!requiresAction && <p className="text-xs text-ink-secondary">This selection produces analysis only. No paper order will be submitted.</p>}
        {requiresAction && !actionAvailable && <p className="text-xs text-sell">No shares are available under the current balance, position or stop limits. Review the policy or run fresh research.</p>}
        <p className="text-[11px] text-muted">Sizing is an estimate. Server limits, daily loss, correlation and current prices can further restrict an order. Paper fills do not model slippage or fees.</p>
      </div>}
      {step === 4 && <div className="flex items-start gap-3 rounded-lg border border-buy/30 bg-buy-soft p-4">
        <CheckCircle2 className="shrink-0 text-buy" size={20} />
        <div><h3 className="h3">Workflow complete</h3><p className="mt-1 text-xs text-ink-secondary">{result?.execution ? `Paper action: ${result.execution.side} · ${result.execution.status}` : "Research completed without an order."}</p></div>
      </div>}
      {validationError && <p role="alert" className="mt-3 text-xs text-sell">{validationError}</p>}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
        {step > 0 && step < 4 ? <Button variant="secondary" onClick={back} disabled={busy}><ArrowLeft size={14} />{step === 3 ? "Refresh research" : "Back"}</Button> : <span />}
        {step < 2 && <Button variant="primary" onClick={() => {
          if (step === 0 && (!ticker.trim() || !requestText.trim())) {
            setValidationError("Choose a ticker and enter a research request.");
          } else advance(step + 1);
        }}>Continue <ArrowRight size={14} /></Button>}
        {step === 2 && <Button variant="primary" onClick={research} disabled={busy}><Play size={14} />{busy ? "Researching…" : "Run research"}</Button>}
        {step === 3 && (requiresAction
          ? <Button variant="primary" onClick={() => setConfirm(true)} disabled={busy || !actionAvailable}><ShieldCheck size={14} />Review and validate</Button>
          : <Button variant="primary" onClick={() => advance(4)}>Finish <Check size={14} /></Button>)}
        {step === 4 && <Button variant="secondary" onClick={reset}><RotateCcw size={14} />Start again</Button>}
      </div>
      {busy && <div role="status" className="mt-3 flex items-center gap-2 text-xs text-ink-secondary"><Activity className="animate-pulse" size={15} />Processing request · {duration(elapsed)}</div>}
      {message && <div role="status" className="fixed bottom-5 right-5 z-50 flex items-center gap-2 rounded-xl border border-border bg-paper px-4 py-3 text-sm shadow-xl"><CheckCircle2 size={17} className="text-buy" />{message}</div>}
      <ConfirmDialog open={confirm} title="Validate paper action" description={`Submit the reviewed ${result?.signal ?? ""} action for ${result?.ticker ?? ""} at a reference price of ${money(result?.price_mad ?? 0)}? The server will check current prices and risk limits again.`}
        confirmLabel="Validate paper action" onCancel={() => setConfirm(false)} onConfirm={execute} />
    </Card>
  );
}
