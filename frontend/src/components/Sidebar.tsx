import { useEffect } from "react";
import {
  Activity,
  BarChart3,
  Bell,
  Bot,
  Briefcase,
  ChevronLeft,
  ChevronRight,
  FlaskConical,
  LayoutGrid,
  GraduationCap,
  Globe2,
  List,
  Menu,
  Send,
  Settings,
  X,
  Zap,
  type LucideIcon,
} from "lucide-react";
import type { Page } from "@/types";

export const NAV_ITEMS: { page: Page; label: string; icon: LucideIcon }[] = [
  { page: "dashboard", label: "Dashboard", icon: LayoutGrid },
  { page: "watchlist", label: "Watchlist", icon: List },
  { page: "analysis", label: "Analysis", icon: BarChart3 },
  { page: "learning", label: "Learning", icon: GraduationCap },
  { page: "casablanca-market", label: "Casablanca market", icon: Globe2 },
  { page: "demo", label: "Demo trading lab", icon: Bot },
  { page: "portfolios", label: "Portfolios & Risk", icon: Briefcase },
  { page: "backtests", label: "Backtesting", icon: FlaskConical },
  { page: "auto-trading", label: "Auto Trading", icon: Zap },
  { page: "alerts", label: "Alerts & Live", icon: Bell },
  { page: "telegram", label: "Telegram", icon: Send },
  { page: "settings", label: "Settings", icon: Settings },
];

export type ConnectionState = "checking" | "ready" | "offline";

interface SidebarProps {
  page: Page;
  setPage: (page: Page) => void;
  collapsed: boolean;
  setCollapsed: (collapsed: boolean) => void;
  mobileOpen: boolean;
  setMobileOpen: (open: boolean) => void;
  connection: ConnectionState;
  unackAlerts: number;
}

export function Sidebar({
  page,
  setPage,
  collapsed,
  setCollapsed,
  mobileOpen,
  setMobileOpen,
  connection,
  unackAlerts,
}: SidebarProps) {
  useEffect(() => {
    if (!mobileOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobileOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [mobileOpen, setMobileOpen]);

  const navContent = (isMobile: boolean) => (
    <div className="flex h-full flex-col bg-panel">
      <div className="flex items-center justify-between h-14 px-4 border-b border-border shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="flex h-6 w-6 items-center justify-center rounded bg-ink text-paper shrink-0">
            <Activity size={14} strokeWidth={2.2} />
          </div>
          {(!collapsed || isMobile) && (
            <span className="text-sm font-semibold text-ink tracking-tight mono truncate">
              TradeMind
            </span>
          )}
        </div>
        {isMobile ? (
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="p-1.5 text-muted hover:text-ink rounded-md hover:bg-panel-hover"
            aria-label="Close navigation menu"
          >
            <X className="h-4 w-4" />
          </button>
        ) : (
          <button
            type="button"
            onClick={() => setCollapsed(!collapsed)}
            className="p-1.5 text-muted hover:text-ink rounded-md hover:bg-panel-hover shrink-0"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        )}
      </div>

      <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-1" aria-label="Main navigation">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = page === item.page;
          const showBadge = item.page === "alerts" && unackAlerts > 0;
          return (
            <button
              key={item.page}
              type="button"
              onClick={() => {
                setPage(item.page);
                if (isMobile) setMobileOpen(false);
              }}
              title={collapsed && !isMobile ? item.label : undefined}
              className={`flex items-center justify-between gap-2.5 rounded-md px-3 py-2 text-sm transition w-full text-left ${
                active
                  ? "bg-paper text-ink font-medium border border-border"
                  : "text-ink-secondary hover:bg-panel-hover hover:text-ink border border-transparent"
              } ${collapsed && !isMobile ? "justify-center px-2" : ""}`}
              aria-current={active ? "page" : undefined}
            >
              <span className="flex items-center gap-2.5 min-w-0">
                <span className={`shrink-0 ${active ? "text-buy" : "text-muted"}`}>
                  <Icon size={18} strokeWidth={1.75} />
                </span>
                {(!collapsed || isMobile) && (
                  <span className="whitespace-nowrap truncate">{item.label}</span>
                )}
              </span>
              {showBadge && (!collapsed || isMobile) && (
                <span className="mono text-[10px] font-semibold px-1.5 py-0.5 rounded bg-sell-soft text-sell border border-sell/20">
                  {unackAlerts > 99 ? "99+" : unackAlerts}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="border-t border-border px-3.5 py-3 shrink-0">
        <div className="flex items-center gap-2 text-xs">
          <div
            className={`status-dot ${
              connection === "ready" ? "live" : connection === "offline" ? "offline" : ""
            }`}
          />
          {(!collapsed || isMobile) && (
            <span className="text-ink-secondary truncate">
              {connection === "ready"
                ? "API connected"
                : connection === "offline"
                ? "API unreachable"
                : "Checking API…"}
            </span>
          )}
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop rail */}
      <aside
        className={`hidden lg:flex flex-col border-r border-border bg-panel shrink-0 transition-all duration-150 ${
          collapsed ? "w-[68px]" : "w-60"
        }`}
      >
        {navContent(false)}
      </aside>

      {/* Mobile slide-over drawer */}
      {mobileOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex" role="dialog" aria-modal="true" aria-label="Navigation">
          <div
            className="fixed inset-0 bg-ink/40 backdrop-blur-[1px]"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 max-w-[82vw] h-full border-r border-border bg-panel">
            {navContent(true)}
          </aside>
        </div>
      )}
    </>
  );
}

interface TopBarProps {
  page: Page;
  onOpenMobileMenu: () => void;
  portfolios: string[];
  activePortfolio: string;
  onSelectPortfolio: (name: string) => void;
  connection: ConnectionState;
}

export function TopBar({
  page,
  onOpenMobileMenu,
  portfolios,
  activePortfolio,
  onSelectPortfolio,
  connection,
}: TopBarProps) {
  const current = NAV_ITEMS.find((n) => n.page === page);

  return (
    <header className="sticky top-0 z-30 h-14 bg-paper/95 backdrop-blur border-b border-border px-3 sm:px-6 flex items-center justify-between gap-3">
      <div className="flex items-center gap-2.5 min-w-0">
        <button
          type="button"
          className="lg:hidden p-2 -ml-1 text-ink-secondary hover:text-ink rounded-md hover:bg-panel-hover"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </button>
        <span className="lg:hidden mono text-sm font-semibold text-ink">TradeMind</span>
        <span className="lg:hidden text-border">/</span>
        <span className="text-xs sm:text-sm font-medium text-ink-secondary truncate">
          {current?.label ?? "Dashboard"}
        </span>
      </div>

      <div className="flex items-center gap-2.5 shrink-0">
        <div className="flex items-center gap-1.5">
          <label htmlFor="global-portfolio-select" className="hidden sm:inline text-[11px] uppercase tracking-wider text-muted font-semibold">
            Account
          </label>
          <select
            id="global-portfolio-select"
            value={activePortfolio}
            onChange={(e) => onSelectPortfolio(e.target.value)}
            className="input py-1 px-2 text-xs mono w-auto min-w-[96px] max-w-[140px]"
            aria-label="Active paper trading portfolio"
          >
            {(portfolios.length ? portfolios : ["default"]).map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>
        </div>

        <div
          className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-md border border-border bg-panel text-[11px] text-ink-secondary"
          title="Backend readiness status"
        >
          <span
            className={`status-dot ${
              connection === "ready" ? "live" : connection === "offline" ? "offline" : ""
            }`}
          />
          <span>{connection === "ready" ? "Live" : connection === "offline" ? "Offline" : "…"}</span>
        </div>
      </div>
    </header>
  );
}
