import { useEffect } from "react";
import {
  ArrowLeft, ArrowRight, BarChart3, Bell, Bot, Briefcase, Check, FlaskConical,
  Globe2, GraduationCap, LayoutGrid, List, Send, Settings, X, Zap, type LucideIcon,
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

interface GuideProps {
  step: number;
  onStep: (step: number) => void;
  onClose: () => void;
}

export function PlatformGuide({ step, onStep, onClose }: GuideProps) {
  const item = guideSteps[step];
  const Icon = item.icon;
  useEffect(() => {
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [onClose]);

  return (
      <aside role="region" aria-labelledby="platform-guide-title" className="fixed bottom-4 right-4 z-40 w-[min(24rem,calc(100vw-2rem))] rounded-2xl border border-border bg-paper p-4 shadow-2xl sm:bottom-6 sm:right-6">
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
      <p className="mt-1 text-sm leading-relaxed text-ink-secondary">{item.description}</p>
      <div className="mt-4 flex items-center justify-between gap-2">
        <Button variant="secondary" size="sm" disabled={step === 0} onClick={() => onStep(step - 1)}><ArrowLeft size={14} />Back</Button>
        {step === guideSteps.length - 1
          ? <Button variant="primary" size="sm" onClick={onClose}><Check size={14} />Finish</Button>
          : <Button variant="primary" size="sm" onClick={() => onStep(step + 1)}>Next feature <ArrowRight size={14} /></Button>}
      </div>
    </aside>
  );
}

export function guidePage(step: number): Page {
  return guideSteps[Math.max(0, Math.min(step, guideSteps.length - 1))].page;
}

export function guideStepForPage(page: Page): number {
  return guideSteps.findIndex((step) => step.page === page);
}
