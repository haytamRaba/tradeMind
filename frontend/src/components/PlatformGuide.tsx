import { useEffect, useState } from "react";
import {
  ArrowLeft, ArrowRight, BarChart3, Bell, Bot, Briefcase, Check, FlaskConical,
  Globe2, GraduationCap, LayoutGrid, List, Send, Settings, X, Zap, BookOpen, type LucideIcon,
} from "lucide-react";
import { Button } from "@/components/Button";
import type { Page } from "@/types";

const STORAGE_KEY = "trademind_platform_guide";

export interface GuidePreferences {
  enabled: boolean;
  completed: boolean;
}

export function readGuidePreferences(): GuidePreferences {
  try {
    const value = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "null") as Partial<GuidePreferences> | null;
    return { enabled: value?.enabled !== false, completed: value?.completed === true };
  } catch {
    return { enabled: true, completed: false };
  }
}

export function saveGuidePreferences(value: GuidePreferences) {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(value)); } catch { /* Storage may be unavailable. */ }
}

const guideSteps: { page: Page; title: string; icon: LucideIcon; description: string }[] = [
  { page: "dashboard", title: "Dashboard", icon: LayoutGrid, description: "Start here for your paper account balance, market charts and the current trading engine status." },
  { page: "watchlist", title: "Watchlist", icon: List, description: "Keep the symbols you care about together and open a ticker in Analysis." },
  { page: "analysis", title: "Market Analysis", icon: BarChart3, description: "Explore price history, strategy signals and research evidence before considering a paper trade." },
  { page: "learning", title: "Learning", icon: GraduationCap, description: "Follow the planned learning path and open resources from Moroccan market institutions." },
  { page: "casablanca-market", title: "Casablanca market", icon: Globe2, description: "Explore the published market snapshot, listed companies and sector capitalization." },
  { page: "demo", title: "Trading lab", icon: Bot, description: "Set up a DH paper account, choose an algorithm and agent, then review a proposed action before validation." },
  { page: "portfolios", title: "Portfolios & Risk", icon: Briefcase, description: "Review paper holdings, exposure and portfolio risk. Use the available tools to preview rebalancing." },
  { page: "backtests", title: "Backtesting", icon: FlaskConical, description: "Explore how a strategy would have behaved on historical data. Results are simulations." },
  { page: "auto-trading", title: "Auto Trading", icon: Zap, description: "Inspect the automated paper trading engine, its settings and recent decisions." },
  { page: "alerts", title: "Alerts & Live", icon: Bell, description: "Review market and portfolio alerts and acknowledge them as you work through the list." },
  { page: "telegram", title: "Telegram", icon: Send, description: "Open the Telegram integration page to review available messaging controls." },
  { page: "settings", title: "Configurations", icon: Settings, description: "Manage model access, agent names and the platform guide. You can reopen this walkthrough here any time." },
];

const glossary: Record<string, { definition: string; example: string }> = {
  "paper account": { definition: "A simulated account used to practice trading without placing real orders.", example: "A paper account can start with a virtual 10,000 DH." },
  "paper trade": { definition: "A simulated buy or sell used to practice a trading decision.", example: "A paper trade records a purchase without sending an order to a broker." },
  "market charts": { definition: "Charts that show how a market price changes over time.", example: "A one month chart shows the price movement during that period." },
  "ticker": { definition: "A short symbol used to identify a listed security.", example: "MSFT is the ticker for Microsoft." },
  "strategy signals": { definition: "Buy, sell or hold indications produced by rules that analyze market data.", example: "A moving average rule may produce a hold signal." },
  "research evidence": { definition: "Information used to support an analysis, such as price indicators or company data.", example: "A price trend can be one piece of research evidence." },
  "sector capitalization": { definition: "The combined market value of listed companies in an industry sector.", example: "Banking sector capitalization adds the market values of listed banks." },
  "DH": { definition: "The Moroccan dirham, Morocco’s currency. Its international currency code is MAD.", example: "100 DH is 100 Moroccan dirhams." },
  "algorithm": { definition: "A set of rules used to calculate or evaluate a result.", example: "A trend algorithm compares price indicators to assess direction." },
  "agent": { definition: "A software component assigned a specific task, such as researching or preparing a paper action.", example: "The teacher agent explains a proposed action before validation." },
  "exposure": { definition: "The amount of a portfolio invested in an asset or group of assets.", example: "A position worth 1,000 DH adds 1,000 DH of exposure." },
  "portfolio risk": { definition: "The possibility that the value of a collection of investments will fall.", example: "Holding several similar stocks can increase shared risk." },
  "rebalancing": { definition: "Adjusting holdings to bring a portfolio closer to its desired allocation.", example: "Reducing an overweight holding can restore the intended mix." },
  "historical data": { definition: "Past observations, such as prices and trading volumes.", example: "Last year’s daily closing prices are historical data." },
  "backtesting": { definition: "Running a strategy against past data to see how it would have behaved.", example: "A backtest can compare a strategy with buying and holding." },
  "automated paper trading": { definition: "A system that uses rules to submit simulated orders after activation.", example: "An automated paper trading rule can record a simulated exit." },
  "model access": { definition: "The configuration that allows optional AI models to assist with explanations.", example: "An API key can enable model assisted research summaries." },
  "market institutions": { definition: "Organizations that support, operate or oversee financial markets.", example: "The Bourse de Casablanca operates Morocco’s stock exchange." },
  "market snapshot": { definition: "A view of market information captured at a particular time.", example: "A session snapshot can show the market value of listed companies." },
  "alerts": { definition: "Notifications that draw attention to a market or portfolio event.", example: "An alert can indicate that a price crossed a selected level." },
  "trading engine": { definition: "The software that evaluates trading rules and manages simulated actions.", example: "The trading engine can check a paper order against risk limits." },
  "Telegram": { definition: "A messaging application that can receive notifications through a configured integration.", example: "A Telegram bot can deliver an alert to a chat." },
};

const glossaryPattern = new RegExp(
  `\\b(${Object.keys(glossary).sort((a, b) => b.length - a.length).map((term) => term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})\\b`,
  "gi",
);

function glossaryEntry(term: string) {
  const key = Object.keys(glossary).find((word) => word.toLowerCase() === term.toLowerCase());
  return key ? glossary[key] : undefined;
}

function HighlightedText({ text, selected, onSelect }: {
  text: string;
  selected: string | null;
  onSelect: (term: string) => void;
}) {
  return <>{text.split(glossaryPattern).map((part, index) => glossaryEntry(part)
    ? <button key={index} type="button" aria-expanded={selected?.toLowerCase() === part.toLowerCase()}
      onClick={() => onSelect(part)} className="rounded bg-hold-soft px-0.5 text-ink underline decoration-dotted underline-offset-2">{part}</button>
    : <span key={index}>{part}</span>)}</>;
}

interface GuideProps {
  step: number;
  onStep: (step: number) => void;
  onClose: () => void;
}

export function PlatformGuide({ step, onStep, onClose }: GuideProps) {
  const item = guideSteps[step];
  const Icon = item.icon;
  const [selectedTerm, setSelectedTerm] = useState<string | null>(null);
  const entry = selectedTerm ? glossaryEntry(selectedTerm) : undefined;
  useEffect(() => setSelectedTerm(null), [step]);
  useEffect(() => {
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        if (selectedTerm) setSelectedTerm(null);
        else onClose();
      }
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [onClose, selectedTerm]);

  return (
    <div className="fixed bottom-4 right-4 z-40 flex max-h-[calc(100vh-2rem)] w-[min(24rem,calc(100vw-2rem))] flex-col-reverse gap-2 sm:bottom-6 sm:right-6 lg:w-auto lg:flex-row lg:items-end">
      {selectedTerm && entry && <aside role="region" aria-label="Glossary definition" className="overflow-y-auto rounded-2xl border border-border bg-paper p-4 shadow-xl lg:w-64">
        <div className="flex items-center justify-between gap-2">
          <span className="flex items-center gap-2 text-xs text-ink-secondary"><BookOpen size={15} />Glossary</span>
          <button type="button" aria-label="Close definition" title="Close definition" onClick={() => setSelectedTerm(null)} className="rounded-lg p-1.5 text-ink-secondary hover:bg-panel"><X size={15} /></button>
        </div>
        <h3 className="mt-2 text-base font-semibold text-ink">{selectedTerm}</h3>
        <p className="mt-1 text-sm leading-relaxed text-ink-secondary">{entry.definition}</p>
        <p className="mt-3 rounded-lg bg-panel p-2 text-xs leading-relaxed text-ink-secondary">{entry.example}</p>
      </aside>}
      <aside role="region" aria-labelledby="platform-guide-title" className="shrink-0 rounded-2xl border border-border bg-paper p-4 shadow-2xl lg:w-96">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2 text-xs font-medium text-ink-secondary">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-panel text-ink"><Icon size={18} /></span>
          <span>Platform guide · {step + 1} of {guideSteps.length}</span>
        </div>
        <button type="button" aria-label="Close platform guide" title="Close guide" onClick={onClose} className="rounded-lg p-1.5 text-ink-secondary hover:bg-panel"><X size={16} /></button>
      </div>
      <div className="mt-3 flex gap-1" aria-hidden="true">
        {guideSteps.map((entry, index) => <span key={entry.page} className={`h-1 flex-1 rounded-full ${index <= step ? "bg-buy" : "bg-border"}`} />)}
      </div>
      <h2 id="platform-guide-title" className="mt-3 text-lg font-semibold text-ink">{item.title}</h2>
      <p className="mt-1 text-sm leading-relaxed text-ink-secondary"><HighlightedText text={item.description} selected={selectedTerm} onSelect={setSelectedTerm} /></p>
      <div className="mt-4 flex items-center justify-between gap-2">
        <Button variant="secondary" size="sm" disabled={step === 0} onClick={() => onStep(step - 1)}><ArrowLeft size={14} />Back</Button>
        {step === guideSteps.length - 1
          ? <Button variant="primary" size="sm" onClick={onClose}><Check size={14} />Finish</Button>
          : <Button variant="primary" size="sm" onClick={() => onStep(step + 1)}>Next feature <ArrowRight size={14} /></Button>}
      </div>
      </aside>
    </div>
  );
}

export function guidePage(step: number): Page {
  return guideSteps[Math.max(0, Math.min(step, guideSteps.length - 1))].page;
}

export function guideStepForPage(page: Page): number {
  return guideSteps.findIndex((step) => step.page === page);
}
