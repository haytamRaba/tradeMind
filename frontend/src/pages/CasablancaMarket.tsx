import { ExternalLink, Info } from "lucide-react";
import { Card } from "@/components/Card";
import { SectionHeader } from "@/components/SectionHeader";
import {
  CASABLANCA_MARKET_CAP,
  CASABLANCA_SECTORS,
  CASABLANCA_SNAPSHOT_DATE,
  CASABLANCA_TOP_STOCKS,
} from "@/data/casablancaMarket";

const money = new Intl.NumberFormat("fr-MA", {
  style: "currency",
  currency: "MAD",
  maximumFractionDigits: 0,
});

function SectorChart() {
  const radius = 62;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <div className="flex flex-col items-center gap-5 sm:flex-row">
      <svg viewBox="0 0 160 160" className="h-44 w-44 shrink-0" role="img" aria-label="Sector shares of Casablanca market capitalization">
        <circle cx="80" cy="80" r={radius} fill="none" stroke="var(--border)" strokeWidth="20" />
        {CASABLANCA_SECTORS.map((sector) => {
          const dash = (sector.share / 100) * circumference;
          const currentOffset = offset;
          offset += dash;
          return (
            <circle
              key={sector.name}
              cx="80"
              cy="80"
              r={radius}
              fill="none"
              stroke={sector.color}
              strokeWidth="20"
              strokeDasharray={`${dash} ${circumference - dash}`}
              strokeDashoffset={-currentOffset}
              transform="rotate(-90 80 80)"
            />
          );
        })}
        <text x="80" y="75" textAnchor="middle" className="fill-ink" fontSize="10">Market cap</text>
        <text x="80" y="91" textAnchor="middle" className="fill-ink" fontSize="9">by sector</text>
      </svg>
      <ul className="grid w-full grid-cols-1 gap-x-5 gap-y-2 sm:grid-cols-2">
        {CASABLANCA_SECTORS.map((sector) => (
          <li key={sector.name} className="flex items-center justify-between gap-3 text-xs">
            <span className="flex min-w-0 items-center gap-2 text-ink-secondary">
              <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ backgroundColor: sector.color }} />
              <span className="truncate">{sector.name}</span>
            </span>
            <span className="mono tabular-nums text-ink">{sector.share.toFixed(1)}%</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function CasablancaMarket() {
  return (
    <div className="space-y-6">
      <SectionHeader
        title="Casablanca market"
        subtitle="Listed equities and sector capitalization, presented in the style of the Bourse de Casablanca market tables."
        actions={(
          <a className="panel inline-flex items-center gap-2 rounded-md px-3 py-2 text-xs font-medium text-ink-secondary hover:text-ink" href="https://www.casablanca-bourse.com/en/live-market/overview" target="_blank" rel="noreferrer">
            Open live market <ExternalLink size={14} />
          </a>
        )}
      />

      <div className="panel flex items-start gap-2.5 border border-border p-3 text-xs text-ink-secondary">
        <Info size={15} className="mt-0.5 shrink-0 text-muted" />
        <p>Official Bourse de Casablanca snapshot for {new Date(`${CASABLANCA_SNAPSHOT_DATE}T12:00:00`).toLocaleDateString(undefined, { dateStyle: "long" })}. This page shows the published session snapshot; intraday quotes are available on the exchange website.</p>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-1">
          <span className="label">Total market capitalization</span>
          <p className="mono mt-2 text-2xl font-bold tabular-nums">{money.format(CASABLANCA_MARKET_CAP)}</p>
          <p className="mt-1 text-xs text-muted">MAD · session snapshot</p>
        </Card>
        <Card className="lg:col-span-2" header={<h2 className="h3">Sectoral capitalization</h2>}>
          <SectorChart />
        </Card>
      </div>

      <Card padded={false}>
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-3">
          <div>
            <h2 className="h3">Largest listed companies</h2>
            <p className="mt-1 text-[11px] text-muted">Ranked by market capitalization · {CASABLANCA_SNAPSHOT_DATE}</p>
          </div>
          <a className="text-xs font-medium text-ink-secondary underline underline-offset-2 hover:text-ink" href="https://www.casablanca-bourse.com/en/market-data/capitalisation" target="_blank" rel="noreferrer">Official capitalization data</a>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[680px] text-left text-xs">
            <thead className="bg-panel text-[10px] uppercase tracking-wide text-muted">
              <tr>
                <th className="px-4 py-3 font-medium">Instrument</th>
                <th className="px-4 py-3 font-medium">Sector</th>
                <th className="px-4 py-3 text-right font-medium">Capitalization (MAD)</th>
                <th className="px-4 py-3 text-right font-medium">Session</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {CASABLANCA_TOP_STOCKS.map((stock) => (
                <tr key={stock.ticker} className="hover:bg-panel/60">
                  <td className="px-4 py-3"><span className="mono mr-2 text-muted">{stock.ticker}</span><span className="font-medium text-ink">{stock.name}</span></td>
                  <td className="px-4 py-3 text-ink-secondary">{stock.sector}</td>
                  <td className="mono px-4 py-3 text-right tabular-nums text-ink">{money.format(stock.marketCap)}</td>
                  <td className="px-4 py-3 text-right text-muted">{CASABLANCA_SNAPSHOT_DATE}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
