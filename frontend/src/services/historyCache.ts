import type { MarketBar } from "@/types";

export interface MarketHistory {
  ticker: string;
  count: number;
  data: MarketBar[];
}

const HISTORY_TTL_MS = 30_000;
const LIVE_BAR_TTL_MS = 120_000;
const MAX_CACHED_BARS = 2_000;
const MAX_CACHED_HISTORIES = 250;
const DAILY_TIMEFRAMES = new Set(["1mo", "3mo", "6mo", "1y", "5y"]);
const historyCache = new Map<string, { value: MarketHistory; expiresAt: number }>();
const latestLiveBars = new Map<string, { bar: MarketBar; receivedAt: number }>();

function cacheKey(
  ticker: string,
  options?: { timeframe?: string; start?: string; end?: string }
): string {
  return [
    ticker.trim().toUpperCase(),
    options?.timeframe ?? "",
    options?.start ?? "",
    options?.end ?? "",
  ].join("|");
}

export function getCachedHistory(
  ticker: string,
  options?: { timeframe?: string; start?: string; end?: string }
): MarketHistory | undefined {
  const key = cacheKey(ticker, options);
  const cached = historyCache.get(key);
  if (!cached) return undefined;
  if (cached.expiresAt <= Date.now()) {
    historyCache.delete(key);
    return undefined;
  }
  return cached.value;
}

export function setCachedHistory(
  ticker: string,
  options: { timeframe?: string; start?: string; end?: string } | undefined,
  value: MarketHistory
): void {
  const now = Date.now();
  const key = cacheKey(ticker, options);
  for (const [key, cached] of historyCache.entries()) {
    if (cached.expiresAt <= now) historyCache.delete(key);
  }
  while (!historyCache.has(key) && historyCache.size >= MAX_CACHED_HISTORIES) {
    const oldestKey = historyCache.keys().next().value;
    if (!oldestKey) break;
    historyCache.delete(oldestKey);
  }
  const latestLive = latestLiveBars.get(ticker.trim().toUpperCase());
  const withLiveBar =
    latestLive && now - latestLive.receivedAt < LIVE_BAR_TTL_MS
      ? mergeMarketBar(value.data, latestLive.bar, options?.timeframe)
      : value.data;
  historyCache.set(cacheKey(ticker, options), {
    value: { ...value, data: withLiveBar, count: withLiveBar.length },
    expiresAt: now + HISTORY_TTL_MS,
  });
}

export function mergeMarketBar(
  bars: MarketBar[],
  incoming: MarketBar,
  timeframe?: string
): MarketBar[] {
  const incomingTime = Date.parse(incoming.timestamp);
  const next = [...bars];
  const incomingDay = new Date(incomingTime).toISOString().slice(0, 10);
  const existingIndex = next.findIndex((bar) => {
    if (DAILY_TIMEFRAMES.has(timeframe ?? "")) {
      return new Date(Date.parse(bar.timestamp)).toISOString().slice(0, 10) === incomingDay;
    }
    return Date.parse(bar.timestamp) === incomingTime;
  });

  if (existingIndex >= 0) {
    const existing = next[existingIndex];
    next[existingIndex] = DAILY_TIMEFRAMES.has(timeframe ?? "")
      ? {
          ...incoming,
          timestamp: existing.timestamp,
          open: existing.open,
          high: Math.max(existing.high, incoming.high),
          low: Math.min(existing.low, incoming.low),
          volume: Math.max(existing.volume, incoming.volume),
        }
      : incoming;
  } else {
    next.push(incoming);
  }

  next.sort((left, right) => Date.parse(left.timestamp) - Date.parse(right.timestamp));
  return next.slice(-MAX_CACHED_BARS);
}

export function mergeLiveMarketBar(ticker: string, incoming: MarketBar): void {
  const prefix = ticker.trim().toUpperCase() + "|";
  const normalizedTicker = ticker.trim().toUpperCase();
  const now = Date.now();
  if (latestLiveBars.size >= 200 && !latestLiveBars.has(normalizedTicker)) {
    const oldestTicker = latestLiveBars.keys().next().value;
    if (oldestTicker) latestLiveBars.delete(oldestTicker);
  }
  latestLiveBars.set(normalizedTicker, { bar: incoming, receivedAt: now });
  for (const [key, cached] of historyCache.entries()) {
    if (cached.expiresAt <= now) {
      historyCache.delete(key);
      continue;
    }
    if (!key.startsWith(prefix)) continue;
    const timeframe = key.split("|")[1];
    const data = mergeMarketBar(cached.value.data, incoming, timeframe);
  historyCache.set(key, {
      value: { ...cached.value, count: data.length, data },
      expiresAt: now + HISTORY_TTL_MS,
    });
  }
}
