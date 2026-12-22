import { useCallback, useEffect, useRef, useState } from "react";
import { Bookmark, ExternalLink, Eye, EyeOff, RefreshCw } from "lucide-react";
import { Card } from "@/components/Card";
import { api } from "@/services/api";

export interface MoroccoMarket {
  indices?: string[][];
  board?: string[][];
  observations?: Record<string, { time: string; value: number }[]>;
  indices_url?: string;
  board_url?: string;
  source_date?: string | null;
  fetched_at: string | null;
  stale: boolean;
  unavailable?: boolean;
  board_unavailable?: boolean;
  indices_unavailable?: boolean;
}

interface NewsItem {
  title: string;
  url: string;
  source: string;
}

export interface MoroccoNews {
  items?: NewsItem[];
  source_url?: string;
  fetched_at: string | null;
  stale: boolean;
  unavailable?: boolean;
}

const FOLLOWED_KEY = "trademind_morocco_followed_news";
const INDICES_URL = "https://tradingeconomics.com/morocco/stock-market";
const BOARD_URL = "https://www.yuna.ma/bourse/en-direct";

function readFollowed(): NewsItem[] {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(FOLLOWED_KEY) ?? "[]");
    return Array.isArray(value) ? value.filter((item): item is NewsItem =>
      typeof item?.title === "string" && typeof item?.source === "string" &&
      typeof item?.url === "string" && item.url.startsWith("https://aujourdhui.ma/")
    ) : [];
  } catch {
    return [];
  }
}

function SourceLink({ href, children }: { href: string; children: string }) {
  return <a href={href} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-ink-secondary underline hover:text-ink">{children}<ExternalLink size={12} /></a>;
}

function IndexGraph({ market }: { market: MoroccoMarket | null }) {
  const observations = market?.observations ?? {};
  const names = Object.keys(observations);
  const [selected, setSelected] = useState("");
  const name = names.includes(selected) ? selected : names.find((item) => item === "MASI") ?? names[0] ?? "";
  const points = observations[name] ?? [];
  const values = points.map((point) => point.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const path = points.map((point, i) => {
    const x = 12 + (i / Math.max(1, points.length - 1)) * 576;
    const y = 128 - ((point.value - min) / Math.max(max - min, 0.0001)) * 112;
    return `${x},${y}`;
  }).join(" ");
  return (
    <div className="space-y-3">
      <label className="block space-y-1 text-xs text-ink-secondary"><span>Index</span>
        <select className="input w-full max-w-xs" value={name} onChange={(event) => setSelected(event.target.value)} disabled={!names.length}>
          {!names.length && <option value="">No observations yet</option>}
          {names.map((item) => <option key={item}>{item}</option>)}
        </select>
      </label>
      {points.length > 1 ? (
        <svg viewBox="0 0 600 145" className="w-full rounded border border-border bg-panel" role="img" aria-label={`${name} observed index values`}>
          <polyline points={path} fill="none" stroke="currentColor" className="text-buy" strokeWidth="2.5" vectorEffect="non-scaling-stroke" />
        </svg>
      ) : <p className="rounded border border-border bg-panel p-4 text-xs text-ink-secondary">The graph builds as the server collects published index values. At least two observations are needed.</p>}
      {points.length > 0 && <p className="mono text-xs text-ink-secondary">Latest observed value {points[points.length - 1].value.toLocaleString("fr-MA")}</p>}
      <p className="text-[11px] text-muted">Observations collected while the server is running. Exchange prices may be delayed.</p>
    </div>
  );
}

export function MoroccoMarketView() {
  const [view, setView] = useState<"graph" | "bourse">("graph");
  const [category, setCategory] = useState<"overview" | "economics" | "followed">("overview");
  const [newsOpen, setNewsOpen] = useState(false);
  const [marketOpen, setMarketOpen] = useState(true);
  const newsDetails = useRef<HTMLDetailsElement>(null);
  const [market, setMarket] = useState<MoroccoMarket | null>(null);
  const [news, setNews] = useState<MoroccoNews | null>(null);
  const [followed, setFollowed] = useState<NewsItem[]>(readFollowed);
  const [marketError, setMarketError] = useState(false);
  const [newsError, setNewsError] = useState(false);
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    if (!marketOpen) return;
    const controller = new AbortController();
    const load = () => api.moroccoMarket(controller.signal)
      .then((data) => { setMarket(data); setMarketError(false); })
      .catch(() => { if (!controller.signal.aborted) setMarketError(true); });
    void load();
    const timer = window.setInterval(load, 120_000);
    return () => { controller.abort(); window.clearInterval(timer); };
  }, [refresh, marketOpen]);

  useEffect(() => {
    if (!marketOpen || !newsOpen || category === "followed") return;
    const controller = new AbortController();
    setNews(null);
    const load = () => api.moroccoNews(category, controller.signal)
      .then((data) => { setNews(data); setNewsError(false); })
      .catch(() => { if (!controller.signal.aborted) setNewsError(true); });
    void load();
    const timer = window.setInterval(load, 900_000);
    return () => { controller.abort(); window.clearInterval(timer); };
  }, [category, refresh, newsOpen, marketOpen]);

  const toggleFollow = useCallback((item: NewsItem) => {
    setFollowed((current) => {
      const next = current.some((entry) => entry.url === item.url)
        ? current.filter((entry) => entry.url !== item.url) : [...current, item];
      try { localStorage.setItem(FOLLOWED_KEY, JSON.stringify(next)); } catch { /* Storage may be unavailable. */ }
      return next;
    });
  }, []);
  const items = category === "followed" ? followed : news?.items ?? [];

  return (
    <Card header={<div className="flex flex-wrap items-center justify-between gap-2">
      <div><h2 className="h3">Morocco market</h2><p className="mt-1 text-xs text-ink-secondary">Moroccan market indicators, listed shares and news.</p></div>
      <div className="flex items-center gap-2">
        {marketOpen && <button className="panel inline-flex items-center gap-1 px-3 py-2 text-xs" onClick={() => setRefresh((value) => value + 1)}><RefreshCw size={13} />Refresh</button>}
        <button type="button" className="panel p-2 text-ink-secondary" aria-label={marketOpen ? "Hide Morocco market" : "Show Morocco market"} title={marketOpen ? "Hide Morocco market" : "Show Morocco market"} aria-expanded={marketOpen} onClick={() => setMarketOpen((open) => !open)}>
          {marketOpen ? <EyeOff size={17} /> : <Eye size={17} />}
        </button>
      </div>
    </div>}>
      {marketOpen && <>
      <div className="mb-4 flex gap-2" aria-label="Market view">
        {(["graph", "bourse"] as const).map((option) => <button key={option} aria-pressed={view === option} onClick={() => setView(option)} className={`rounded border px-3 py-1.5 text-xs font-medium ${view === option ? "border-ink bg-panel text-ink" : "border-border text-ink-secondary"}`}>{option === "graph" ? "Graph" : "Bourse"}</button>)}
      </div>
      {(marketError || market?.unavailable) && <p className="mb-3 text-xs text-ink-secondary">Market data is temporarily unavailable. <SourceLink href={INDICES_URL}>Open index source</SourceLink></p>}
      {market?.indices_unavailable && !market.unavailable && <p className="mb-3 text-xs text-ink-secondary">Index data is temporarily unavailable.</p>}
      {market?.stale && !market.unavailable && <p className="mb-3 text-xs text-muted">Showing the last available market snapshot.</p>}
      {view === "graph" ? <IndexGraph market={market} /> : (
        <div className="space-y-4">
          <div className="overflow-x-auto"><table className="w-full text-left text-xs"><thead className="text-muted"><tr><th className="p-2">Index</th><th className="p-2">Value</th><th className="p-2">Day</th><th className="p-2">Year</th></tr></thead>
            <tbody className="divide-y divide-border">{market?.indices?.map((row, i) => <tr key={i}>{row.slice(0, 4).map((cell, j) => <td className="p-2" key={j}>{cell}</td>)}</tr>)}</tbody></table></div>
          <h3 className="h3">Casablanca listed shares</h3>
          {market?.board_unavailable && <p className="text-xs text-ink-secondary">Share quotes are temporarily unavailable.</p>}
          <div className="max-h-72 overflow-auto"><table className="w-full text-left text-xs"><thead className="text-muted"><tr><th className="p-2">Instrument</th><th className="p-2">Price (MAD)</th><th className="p-2">Change</th><th className="p-2">Change %</th></tr></thead>
            <tbody className="divide-y divide-border">{market?.board?.map((row, i) => <tr key={i}>{row.slice(0, 4).map((cell, j) => <td className="p-2" key={j}>{cell}</td>)}</tr>)}</tbody></table></div>
          <SourceLink href={BOARD_URL}>Quotes from Yuna</SourceLink>
        </div>
      )}
      <div className="mt-3"><SourceLink href={INDICES_URL}>Index source · Trading Economics</SourceLink></div>
      {market?.source_date && <p className="mt-1 text-[11px] text-muted">Index source date {market.source_date}</p>}
      <details ref={newsDetails} className="mt-5 border-t border-border pt-4" onToggle={(event) => setNewsOpen(event.currentTarget.open)}>
        <summary className="h3 cursor-pointer">Morocco news</summary>
        <button type="button" className="panel mt-3 p-2 text-ink-secondary" aria-label="Hide news" title="Hide news" onClick={() => {
          if (newsDetails.current) newsDetails.current.open = false;
        }}><EyeOff size={15} /></button>
        <div className="my-3 flex flex-wrap gap-3" aria-label="News categories">
          {(["overview", "economics", "followed"] as const).map((option) => <button key={option} aria-pressed={category === option} onClick={() => setCategory(option)} className={`text-xs font-medium capitalize ${category === option ? "text-ink underline" : "text-ink-secondary"}`}>{option}</button>)}
        </div>
        {category !== "followed" && (newsError || news?.unavailable) && <p className="text-xs text-ink-secondary">News is temporarily unavailable. <SourceLink href="https://aujourdhui.ma/category/economie">Open source</SourceLink></p>}
        {!items.length && category === "followed" && <p className="text-xs text-muted">Use the bookmark button on an article to follow it in this browser.</p>}
        <div className="divide-y divide-border">{items.map((item) => {
          const saved = followed.some((entry) => entry.url === item.url);
          return <div key={item.url} className="flex items-start justify-between gap-3 py-2">
            <div><SourceLink href={item.url}>{item.title}</SourceLink><p className="mt-1 text-[11px] text-muted">{item.source}</p></div>
            <button className="panel p-2 text-ink-secondary" aria-label={saved ? "Unfollow article" : "Follow article"} aria-pressed={saved} onClick={() => toggleFollow(item)}><Bookmark size={14} fill={saved ? "currentColor" : "none"} /></button>
          </div>;
        })}</div>
        {news?.stale && !news.unavailable && category !== "followed" && <p className="text-xs text-muted">Showing the last available news listing.</p>}
      </details>
      </>}
    </Card>
  );
}
