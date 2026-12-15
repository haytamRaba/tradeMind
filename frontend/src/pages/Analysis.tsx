import { useCallback, useEffect, useState } from "react";
import { Play, Sparkles, TrendingUp } from "lucide-react";
import { api } from "@/services/api";
import { SignalBadge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { SectionHeader } from "@/components/SectionHeader";
import { Skeleton } from "@/components/Skeleton";
import { StockChart, type Timeframe } from "@/components/StockChart";
import { TickerSelector } from "@/components/TickerSelector";
import type {
  AnalysisResponse,
  DeepResearchResponse,
  MarketBar,
  MarketStreamState,
  PaperOrder,
  PreTradeReview,
} from "@/types";
import { mergeMarketBar } from "@/services/historyCache";

type ResearchTab = "strategies" | "rationale" | "debate" | "news" | "fundamentals";

interface AnalysisProps {
  initialTicker?: string;
  portfolioName: string;
}

export function Analysis({ initialTicker = "MSFT", portfolioName }: AnalysisProps) {
  const [ticker, setTicker] = useState(initialTicker || "MSFT");
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [deep, setDeep] = useState<DeepResearchResponse | null>(null);
  const [bars, setBars] = useState<MarketBar[]>([]);
  const [timeframe, setTimeframe] = useState<Timeframe>("3mo");
  const [tab, setTab] = useState<ResearchTab>("strategies");
  const [loading, setLoading] = useState(false);
  const [chartLoading, setChartLoading] = useState(false);
  const [streamState, setStreamState] = useState<MarketStreamState>("connecting");
  const [deepLoading, setDeepLoading] = useState(false);
  const [executing, setExecuting] = useState(false);
  const [execResult, setExecResult] = useState<PaperOrder | null>(null);
  const [confirmTrade, setConfirmTrade] = useState(false);
  const [showPreTrade, setShowPreTrade] = useState(false);
  const [preTradeLoading, setPreTradeLoading] = useState(false);
  const [preTrade, setPreTrade] = useState<PreTradeReview | null>(null);
  const [preTradeParams, setPreTradeParams] = useState<PreTradeReview["parameters"]>({
    horizon: "medium",
    risk_profile: "balanced",
    objective: "growth",
    focus: "all",
    question: "",
  });
  const [error, setError] = useState("");

  useEffect(() => {
    if (initialTicker) setTicker(initialTicker);
  }, [initialTicker]);

  const runAnalysis = useCallback(async (sym: string, tf: Timeframe, signal?: AbortSignal) => {
    if (!sym) return;
    setLoading(true);
    setDeepLoading(true);
    setError("");
    setExecResult(null);

    try {
      const [a, h] = await Promise.all([
        api.analysis(sym, signal),
        api.history(sym, { timeframe: tf }, signal),
      ]);
      setAnalysis(a);
      setBars(h.data);
      setLoading(false);

      // Load deep research (rationale, debate, news, fundamentals) asynchronously so main view renders fast
      api
        .deepResearch(sym, { period: "6mo", includeNews: true, includeFundamentals: true }, signal)
        .then(setDeep)
        .catch(() => setDeep(null))
        .finally(() => setDeepLoading(false));
    } catch (err: unknown) {
      if ((err as { name?: string })?.name === "AbortError") return;
      setError(err instanceof Error ? err.message : "Analysis failed");
      setAnalysis(null);
      setDeep(null);
      setBars([]);
      setLoading(false);
      setDeepLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!ticker) return;
    const ctrl = new AbortController();
    runAnalysis(ticker, timeframe, ctrl.signal);
    return () => ctrl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ticker]);

  useEffect(() => {
    if (!ticker) return;
    return api.subscribeMarketData(
      ticker,
      (bar) => setBars((current) => mergeMarketBar(current, bar, timeframe)),
      setStreamState
    );
  }, [ticker, timeframe]);

  const handleTimeframeChange = async (tf: Timeframe) => {
    setTimeframe(tf);
    if (!ticker) return;
    setChartLoading(true);
    try {
      const res = await api.history(ticker, { timeframe: tf });
      setBars(res.data);
    } catch {
      // keep existing bars
    } finally {
      setChartLoading(false);
    }
  };

  const handleExecuteTrade = async () => {
    if (!ticker) return;
    setExecuting(true);
    setExecResult(null);
    setError("");
    try {
      const res = await api.executeTrade(ticker, portfolioName);
      setExecResult(res.execution);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Execution failed");
    } finally {
      setExecuting(false);
    }
  };

  const handlePreTradeReview = async () => {
    setPreTradeLoading(true);
    setError("");
    try {
      setPreTrade(await api.preTradeReview(ticker, preTradeParams));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Pre-trade review failed");
    } finally {
      setPreTradeLoading(false);
    }
  };

  const signalColor = (analysis?.ensemble?.signal?.toLowerCase() as "buy" | "sell" | "hold") || "hold";

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Market Analysis & Deep Research"
        subtitle="Multi-method ensemble, deterministic technicals, bull/bear/risk debate, and paper-trade execution."
      />

      <Card>
        <div className="flex flex-col sm:flex-row gap-3 sm:items-end">
          <div className="flex-1 min-w-0">
            <TickerSelector value={ticker} onChange={setTicker} />
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="secondary"
              onClick={() => runAnalysis(ticker, timeframe)}
              disabled={loading || !ticker}
            >
              <Play className="h-3.5 w-3.5" />
              {loading ? "Analyzing…" : "Re-run analysis"}
            </Button>
            <Button
              variant="secondary"
              onClick={() => setShowPreTrade((open) => !open)}
              disabled={loading || !ticker}
            >
              <Sparkles className="h-3.5 w-3.5" />
              Ask research agent
            </Button>
            <Button
              variant="primary"
              onClick={() => setConfirmTrade(true)}
              disabled={executing || loading || !ticker}
            >
              <TrendingUp className="h-3.5 w-3.5" />
              {executing ? "Submitting…" : `Execute in "${portfolioName}"`}
            </Button>
          </div>
        </div>
        {error && <p className="mt-3 text-xs text-sell">{error}</p>}
        {execResult && (
          <div className="mt-3 panel p-3 text-xs flex flex-wrap items-center justify-between gap-2 border-l-2 border-l-buy">
            <div className="flex items-center gap-2">
              <SignalBadge signal={execResult.status} />
              <span className="mono font-semibold">{execResult.side}</span>
              <span className="mono">{execResult.ticker}</span>
              {Number(execResult.quantity) > 0 && (
                <span className="mono">
                  × {Number(execResult.quantity)} @ ${Number(execResult.execution_price).toFixed(2)}
                </span>
              )}
            </div>
            <span className="text-ink-secondary">{execResult.message}</span>
          </div>
        )}
      </Card>

      {showPreTrade && (
        <Card header={<h2 className="h3">Personalized pre-trade review</h2>}>
          <p className="mb-4 text-xs text-ink-secondary">The agent retrieves supporting research and adapts its review to these settings. It does not place orders.</p>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {([
              ["horizon", "Horizon", [["short", "Short term"], ["medium", "Medium term"], ["long", "Long term"]]],
              ["risk_profile", "Risk profile", [["conservative", "Conservative"], ["balanced", "Balanced"], ["aggressive", "Aggressive"]]],
              ["objective", "Objective", [["growth", "Growth"], ["income", "Income"], ["capital_preservation", "Capital preservation"]]],
              ["focus", "Evidence focus", [["all", "All evidence"], ["technical", "Technical"], ["fundamental", "Fundamental"], ["news", "News"], ["risk", "Risk"]]],
            ] as const).map(([key, label, options]) => (
              <label key={key} className="space-y-1 text-xs text-ink-secondary">
                <span>{label}</span>
                <select
                  className="input w-full"
                  value={preTradeParams[key]}
                  onChange={(event) => setPreTradeParams((current) => ({ ...current, [key]: event.target.value } as PreTradeReview["parameters"]))}
                >
                  {options.map(([value, title]) => <option key={value} value={value}>{title}</option>)}
                </select>
              </label>
            ))}
          </div>
          <label className="mt-3 block space-y-1 text-xs text-ink-secondary">
            <span>Question or analysis context</span>
            <input className="input w-full" maxLength={500} value={preTradeParams.question} placeholder="What risks matter for my timeframe?" onChange={(event) => setPreTradeParams((current) => ({ ...current, question: event.target.value }))} />
          </label>
          <Button className="mt-3" variant="secondary" onClick={handlePreTradeReview} disabled={preTradeLoading}>
            <Sparkles className="h-3.5 w-3.5" />{preTradeLoading ? "Reviewing evidence…" : "Generate review"}
          </Button>
          {preTrade && (
            <div className="mt-4 space-y-3 border-t border-border pt-4">
              <div className="panel p-3 text-sm leading-relaxed text-ink">{preTrade.summary}</div>
              <ul className="list-disc space-y-1 pl-5 text-xs text-ink-secondary">{preTrade.considerations.map((item, index) => <li key={index}>{item}</li>)}</ul>
              <div className="grid gap-2 md:grid-cols-2">
                {preTrade.evidence.map((item, index) => <div key={`${item.source}-${index}`} className="panel p-3 text-xs"><span className="label">{item.source} · {item.category}</span><p className="leading-relaxed text-ink-secondary">{item.content}</p></div>)}
              </div>
              <p className="text-[10px] text-muted">Generated {new Date(preTrade.generated_at).toLocaleString()} · {preTrade.source === "openai" ? "AI synthesis grounded in retrieved evidence" : "Evidence retrieval summary"}</p>
            </div>
          )}
        </Card>
      )}

      <ConfirmDialog
        open={confirmTrade}
        title="Execute this paper trade?"
        description={
          "TradeMind will run fresh research for " +
          ticker +
          " and may submit a simulated order to the \"" +
          portfolioName +
          "\" portfolio. All execution remains paper trading."
        }
        confirmLabel="Validate & execute"
        onCancel={() => setConfirmTrade(false)}
        onConfirm={handleExecuteTrade}
      />

      {loading && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <Skeleton className="h-56 w-full" />
          </Card>
          <Card>
            <Skeleton className="h-56 w-full" />
          </Card>
        </div>
      )}

      {!loading && analysis && (
        <>
          <div className="grid gap-4 lg:grid-cols-12">
            {/* Price Chart */}
            <Card className="lg:col-span-7">
              <StockChart
                bars={bars}
                signal={signalColor}
                height={250}
                ticker={analysis.ticker}
                timeframe={timeframe}
                onTimeframeChange={handleTimeframeChange}
                loading={chartLoading}
                streamState={streamState}
              />
            </Card>

            {/* Ensemble Summary */}
            <Card className="lg:col-span-5" header={<h2 className="h3">6-Method Ensemble</h2>}>
              <div className="flex flex-wrap items-center gap-3 mb-4">
                <SignalBadge signal={analysis.ensemble.signal} />
                <span className="mono text-3xl font-bold tabular-nums">
                  {(analysis.ensemble.confidence * 100).toFixed(0)}%
                </span>
                <span className="mono text-xs text-muted">
                  score {analysis.ensemble.score >= 0 ? "+" : ""}
                  {analysis.ensemble.score.toFixed(3)}
                </span>
              </div>

              {deep?.report && (
                <div className="grid grid-cols-3 gap-2 mb-4 text-xs">
                  <div className="panel p-2">
                    <div className="text-[10px] uppercase text-muted">Reference</div>
                    <div className="mono font-semibold mt-0.5">
                      ${Number(deep.report.latest_price).toFixed(2)}
                    </div>
                  </div>
                  <div className="panel p-2">
                    <div className="text-[10px] uppercase text-muted">Stop Loss</div>
                    <div className="mono font-semibold text-sell mt-0.5">
                      {deep.report.proposed_stop_loss
                        ? `$${Number(deep.report.proposed_stop_loss).toFixed(2)}`
                        : "–"}
                    </div>
                  </div>
                  <div className="panel p-2">
                    <div className="text-[10px] uppercase text-muted">Take Profit</div>
                    <div className="mono font-semibold text-buy mt-0.5">
                      {deep.report.proposed_take_profit
                        ? `$${Number(deep.report.proposed_take_profit).toFixed(2)}`
                        : "–"}
                    </div>
                  </div>
                </div>
              )}

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {Object.entries(analysis.ensemble.method_votes || {}).map(([method, vote]) => (
                  <div key={method} className="panel p-2.5">
                    <div className="flex items-center justify-between gap-1 mb-1">
                      <span className="text-[11px] font-medium capitalize text-ink-secondary truncate">
                        {method}
                      </span>
                      <SignalBadge signal={vote.signal} />
                    </div>
                    <div className="text-[11px] mono text-muted tabular-nums">
                      {(vote.confidence * 100).toFixed(0)}% · wt {(vote.weight * 100).toFixed(0)}%
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          {/* Deep Research Tabs */}
          <Card padded={false}>
            <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 border-b border-border bg-panel">
              <div className="flex flex-wrap gap-1" role="tablist" aria-label="Research details">
                {(
                  [
                    ["strategies", "Strategies & Signals"],
                    ["rationale", "Rationale"],
                    ["debate", "Bull / Bear Debate"],
                    ["news", "News Sentiment"],
                    ["fundamentals", "Fundamentals"],
                  ] as const
                ).map(([id, label]) => (
                  <button
                    key={id}
                    type="button"
                    role="tab"
                    aria-selected={tab === id}
                    onClick={() => setTab(id)}
                    className={`px-3 py-1.5 text-xs rounded-md transition ${
                      tab === id
                        ? "bg-paper text-ink font-semibold border border-border"
                        : "text-ink-secondary hover:text-ink border border-transparent"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
              {deepLoading && (
                <span className="text-[11px] text-muted flex items-center gap-1">
                  <Sparkles className="h-3 w-3" /> Loading explainability…
                </span>
              )}
            </div>

            <div className="p-4 sm:p-5">
              {tab === "strategies" && (
                <div className="space-y-4">
                  {deep?.report?.interpretation && (
                    <div className="panel p-3.5 text-xs sm:text-sm text-ink leading-relaxed">
                      <span className="label">Research Summary ({deep.report.interpretation_source})</span>
                      {deep.report.interpretation}
                    </div>
                  )}

                  {deep?.report?.decision?.strategies && (
                    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                      {deep.report.decision.strategies.map((st) => (
                        <div key={st.strategy} className="panel p-3">
                          <div className="flex items-center justify-between gap-2 mb-1.5">
                            <span className="mono text-xs font-semibold text-ink">{st.strategy}</span>
                            <SignalBadge signal={st.signal} />
                          </div>
                          <p className="text-xs text-ink-secondary leading-relaxed">{st.evidence}</p>
                        </div>
                      ))}
                    </div>
                  )}

                  <div>
                    <h3 className="h3 mb-2">Per-method raw signals</h3>
                    <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                      {analysis.signals.map((s) => (
                        <div key={s.method} className="panel p-3 text-xs">
                          <div className="flex items-center justify-between mb-1">
                            <span className="font-semibold capitalize">{s.method}</span>
                            <SignalBadge signal={s.signal} />
                          </div>
                          <div className="text-muted mono tabular-nums">
                            Confidence {(s.confidence * 100).toFixed(0)}%
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {tab === "rationale" && (
                deep?.rationale ? (
                  <div className="space-y-4">
                    <div className="panel p-4">
                      <div className="flex items-center justify-between gap-2 mb-2">
                        <span className="h3">Investment Thesis ({deep.rationale.source})</span>
                        <SignalBadge signal={deep.rationale.signal} />
                      </div>
                      <p className="text-sm text-ink leading-relaxed">{deep.rationale.thesis}</p>
                    </div>
                    <div className="grid gap-4 md:grid-cols-3">
                      <div className="panel p-3.5">
                        <h4 className="h3 mb-2">Key Factors</h4>
                        <ul className="space-y-1.5 text-xs text-ink-secondary list-disc pl-4">
                          {deep.rationale.key_factors.map((f, i) => <li key={i}>{f}</li>)}
                        </ul>
                      </div>
                      <div className="panel p-3.5">
                        <h4 className="h3 mb-2">Risks</h4>
                        <ul className="space-y-1.5 text-xs text-ink-secondary list-disc pl-4">
                          {deep.rationale.risks.map((r, i) => <li key={i}>{r}</li>)}
                        </ul>
                      </div>
                      <div className="panel p-3.5">
                        <h4 className="h3 mb-2">Invalidation</h4>
                        <ul className="space-y-1.5 text-xs text-ink-secondary list-disc pl-4">
                          {deep.rationale.invalidation_conditions.map((c, i) => <li key={i}>{c}</li>)}
                        </ul>
                      </div>
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-muted">Rationale unavailable for this ticker.</p>
                )
              )}

              {tab === "debate" && (
                deep?.debate ? (
                  <div className="space-y-4">
                    <div className="panel p-4">
                      <div className="flex items-center justify-between mb-1.5">
                        <span className="h3">Judge Summary</span>
                        <SignalBadge signal={deep.debate.signal} />
                      </div>
                      <p className="text-sm text-ink">{deep.debate.judge_summary}</p>
                    </div>
                    <div className="grid gap-4 md:grid-cols-3">
                      <div className="panel p-3.5 border-l-2 border-l-buy">
                        <h4 className="h3 text-buy mb-2">Bull Case</h4>
                        <ul className="space-y-1.5 text-xs text-ink-secondary list-disc pl-4">
                          {deep.debate.bull_case.arguments.map((a, i) => <li key={i}>{a}</li>)}
                        </ul>
                      </div>
                      <div className="panel p-3.5 border-l-2 border-l-sell">
                        <h4 className="h3 text-sell mb-2">Bear Case</h4>
                        <ul className="space-y-1.5 text-xs text-ink-secondary list-disc pl-4">
                          {deep.debate.bear_case.arguments.map((a, i) => <li key={i}>{a}</li>)}
                        </ul>
                      </div>
                      <div className="panel p-3.5 border-l-2 border-l-hold">
                        <h4 className="h3 text-hold mb-2">Risk Desk</h4>
                        <ul className="space-y-1.5 text-xs text-ink-secondary list-disc pl-4">
                          {deep.debate.risk_case.arguments.map((a, i) => <li key={i}>{a}</li>)}
                        </ul>
                      </div>
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-muted">Multi-agent debate unavailable.</p>
                )
              )}

              {tab === "news" && (
                deep?.news_sentiment ? (
                  <div className="space-y-4">
                    <div className="flex flex-wrap items-center gap-3">
                      <SignalBadge signal={deep.news_sentiment.signal} />
                      <span className="text-xs text-ink-secondary">
                        {deep.news_sentiment.summary}
                      </span>
                      <span className="mono text-xs text-muted ml-auto">
                        +{deep.news_sentiment.positive} / {deep.news_sentiment.neutral} neutral / -{deep.news_sentiment.negative}
                      </span>
                    </div>
                    <div className="divide-y divide-border border border-border rounded">
                      {deep.news_sentiment.headlines.length === 0 ? (
                        <p className="p-4 text-xs text-muted">No headlines returned.</p>
                      ) : (
                        deep.news_sentiment.headlines.map((h, i) => (
                          <div key={i} className="p-3 flex items-center justify-between gap-3 text-xs">
                            <span className="text-ink">{h.headline}</span>
                            <SignalBadge signal={h.label} />
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-muted">News sentiment unavailable.</p>
                )
              )}

              {tab === "fundamentals" && (
                deep?.fundamentals ? (
                  <div className="space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <div className="text-sm font-semibold text-ink">
                          {deep.fundamentals.name} ({deep.fundamentals.ticker})
                        </div>
                        <div className="text-xs text-muted">{deep.fundamentals.sector || "Sector unavailable"}</div>
                      </div>
                      <div className="flex items-center gap-2">
                        <SignalBadge signal={deep.fundamentals.rating} />
                        <span className="mono text-lg font-bold">{deep.fundamentals.score}/100</span>
                      </div>
                    </div>
                    <div className="grid gap-4 md:grid-cols-2">
                      <div className="panel p-3.5">
                        <h4 className="h3 text-buy mb-2">Strengths</h4>
                        {deep.fundamentals.strengths.length === 0 ? (
                          <p className="text-xs text-muted">None flagged</p>
                        ) : (
                          <ul className="space-y-1 text-xs text-ink-secondary list-disc pl-4">
                            {deep.fundamentals.strengths.map((s, i) => <li key={i}>{s}</li>)}
                          </ul>
                        )}
                      </div>
                      <div className="panel p-3.5">
                        <h4 className="h3 text-sell mb-2">Weaknesses</h4>
                        {deep.fundamentals.weaknesses.length === 0 ? (
                          <p className="text-xs text-muted">None flagged</p>
                        ) : (
                          <ul className="space-y-1 text-xs text-ink-secondary list-disc pl-4">
                            {deep.fundamentals.weaknesses.map((w, i) => <li key={i}>{w}</li>)}
                          </ul>
                        )}
                      </div>
                    </div>
                    {deep.fundamentals.missing_metrics.length > 0 && (
                      <p className="text-[11px] text-muted">
                        Missing metrics: {deep.fundamentals.missing_metrics.join(", ")}
                      </p>
                    )}
                  </div>
                ) : (
                  <p className="text-xs text-muted">Fundamental checklist unavailable.</p>
                )
              )}
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
