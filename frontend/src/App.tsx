import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { api, setApiKey, setModelApiKey } from "@/services/api";
import { Sidebar, TopBar, type ConnectionState } from "@/components/Sidebar";
import { PageSkeleton } from "@/components/Skeleton";
import {
  PlatformGuide, guidePage, guideStepForPage, readGuidePreferences, saveGuidePreferences,
} from "@/components/PlatformGuide";
import type { Page } from "@/types";

const Dashboard = lazy(() => import("@/pages/Dashboard").then((m) => ({ default: m.Dashboard })));
const Watchlist = lazy(() => import("@/pages/Watchlist").then((m) => ({ default: m.Watchlist })));
const Analysis = lazy(() => import("@/pages/Analysis").then((m) => ({ default: m.Analysis })));
const Portfolios = lazy(() => import("@/pages/Portfolios").then((m) => ({ default: m.Portfolios })));
const Backtests = lazy(() => import("@/pages/Backtests").then((m) => ({ default: m.Backtests })));
const AutoTrading = lazy(() => import("@/pages/AutoTrading").then((m) => ({ default: m.AutoTrading })));
const Alerts = lazy(() => import("@/pages/Alerts").then((m) => ({ default: m.Alerts })));
const Telegram = lazy(() => import("@/pages/Telegram").then((m) => ({ default: m.Telegram })));
const Settings = lazy(() => import("@/pages/Settings").then((m) => ({ default: m.Settings })));
const Learning = lazy(() => import("@/pages/Learning").then((m) => ({ default: m.Learning })));
const CasablancaMarket = lazy(() => import("@/pages/CasablancaMarket").then((m) => ({ default: m.CasablancaMarket })));
const Demo = lazy(() => import("@/pages/Demo").then((m) => ({ default: m.Demo })));

export default function App() {
  const [page, setPage] = useState<Page>("dashboard");
  const [selectedTicker, setSelectedTicker] = useState<string>("MSFT");
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [connection, setConnection] = useState<ConnectionState>("checking");
  const [portfolios, setPortfolios] = useState<string[]>(["default"]);
  const [activePortfolio, setActivePortfolio] = useState<string>("default");
  const [unackAlerts, setUnackAlerts] = useState<number>(0);
  const [guidePreferences, setGuidePreferences] = useState(readGuidePreferences);
  const [guideOpen, setGuideOpen] = useState(() => guidePreferences.enabled && !guidePreferences.completed);
  const [guideStep, setGuideStep] = useState(0);
  const [modelApiKeyState, setModelApiKeyState] = useState(() => {
    const stored = localStorage.getItem("trademind_model_api_key") ?? "";
    if (stored) setModelApiKey(stored);
    return stored;
  });

  useEffect(() => {
    saveGuidePreferences(guidePreferences);
  }, [guidePreferences]);

  useEffect(() => {
    const stored = localStorage.getItem("trademind_api_key") ?? "";
    if (stored) setApiKey(stored);
  }, []);

  const handleModelApiKeyChange = (key: string) => {
    setModelApiKeyState(key);
    setModelApiKey(key);
    localStorage.setItem("trademind_model_api_key", key);
  };

  const refreshGlobalMeta = useCallback(async () => {
    try {
      const health = await api.healthReady();
      setConnection(health.status === "ready" ? "ready" : "offline");
    } catch {
      setConnection("offline");
    }

    api
      .listPortfolios()
      .then((list) => {
        const names = list.map((p) => p.name);
        if (names.length > 0) setPortfolios(names);
      })
      .catch(() => {});

    api
      .alerts(false, 100)
      .then((rows) => setUnackAlerts(rows.length))
      .catch(() => {});
  }, []);

  useEffect(() => {
    refreshGlobalMeta();
    const timer = setInterval(refreshGlobalMeta, 30_000);
    return () => clearInterval(timer);
  }, [refreshGlobalMeta]);

  const navigate = useCallback((target: Page, ticker?: string) => {
    if (ticker) setSelectedTicker(ticker.toUpperCase());
    setPage(target);
    if (guideOpen) {
      const step = guideStepForPage(target);
      if (step >= 0) setGuideStep(step);
    }
  }, [guideOpen]);

  const closeGuide = useCallback(() => {
    setGuideOpen(false);
    setGuidePreferences((current) => ({ ...current, completed: true }));
  }, []);

  const setGuideEnabled = (enabled: boolean) => {
    setGuidePreferences((current) => ({ ...current, enabled, ...(enabled ? { completed: false } : {}) }));
    if (!enabled) setGuideOpen(false);
    else {
      setGuideStep(0);
      setPage("dashboard");
      setGuideOpen(true);
    }
  };

  const replayGuide = () => {
    setGuidePreferences({ enabled: true, completed: false });
    setGuideStep(0);
    setPage("dashboard");
    setGuideOpen(true);
  };

  const stepGuide = (step: number) => {
    setGuideStep(step);
    setPage(guidePage(step));
  };

  return (
    <div className="flex min-h-screen bg-paper text-ink">
      <Sidebar
        page={page}
        setPage={navigate}
        collapsed={collapsed}
        setCollapsed={setCollapsed}
        mobileOpen={mobileOpen}
        setMobileOpen={setMobileOpen}
        connection={connection}
        unackAlerts={unackAlerts}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <TopBar
          page={page}
          onOpenMobileMenu={() => setMobileOpen(true)}
          portfolios={portfolios}
          activePortfolio={activePortfolio}
          onSelectPortfolio={setActivePortfolio}
          connection={connection}
        />

        <main className="flex-1 w-full max-w-[1440px] mx-auto px-3 sm:px-6 lg:px-8 py-5 sm:py-6">
          <Suspense fallback={<PageSkeleton />}>
            {page === "dashboard" && (
              <Dashboard portfolioName={activePortfolio} onNavigate={navigate} />
            )}
            {page === "watchlist" && <Watchlist onInspectTicker={navigate} />}
            {page === "learning" && <Learning />}
            {page === "casablanca-market" && <CasablancaMarket />}
            {page === "demo" && <Demo onNavigate={navigate} />}
            {page === "analysis" && (
              <Analysis initialTicker={selectedTicker} portfolioName={activePortfolio} />
            )}
            {page === "portfolios" && (
              <Portfolios
                activePortfolio={activePortfolio}
                onSelectPortfolio={setActivePortfolio}
                onPortfoliosChanged={refreshGlobalMeta}
              />
            )}
            {page === "backtests" && <Backtests />}
            {page === "auto-trading" && <AutoTrading />}
            {page === "alerts" && <Alerts onAlertsChanged={refreshGlobalMeta} />}
            {page === "telegram" && <Telegram portfolioName={activePortfolio} />}
            {page === "settings" && (
              <Settings
                modelApiKey={modelApiKeyState}
                setModelApiKey={handleModelApiKeyChange}
                onNavigate={navigate}
                guideEnabled={guidePreferences.enabled}
                onGuideEnabledChange={setGuideEnabled}
                onReplayGuide={replayGuide}
              />
            )}
          </Suspense>
        </main>
      </div>
      {guideOpen && <PlatformGuide step={guideStep} onStep={stepGuide} onClose={closeGuide} />}
    </div>
  );
}
