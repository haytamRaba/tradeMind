import React from "react";

type BadgeVariant = "buy" | "sell" | "hold" | "muted";

interface BadgeProps {
  variant?: BadgeVariant;
  children: React.ReactNode;
  className?: string;
}

const VARIANT: Record<BadgeVariant, string> = {
  buy: "badge badge-buy",
  sell: "badge badge-sell",
  hold: "badge badge-hold",
  muted: "badge badge-muted",
};

export function Badge({
  variant = "muted",
  children,
  className,
}: BadgeProps) {
  return (
    <span className={`${VARIANT[variant] ?? VARIANT.muted} ${className ?? ""}`}>
      {children}
    </span>
  );
}

export function SignalBadge({ signal }: { signal: string }) {
  const normalized = (signal || "HOLD").toUpperCase();
  const variant: BadgeVariant =
    normalized === "BUY" || normalized === "BULLISH" || normalized === "FILLED" || normalized === "STRONG_BUY"
      ? "buy"
      : normalized === "SELL" || normalized === "BEARISH" || normalized === "REJECTED" || normalized === "CRITICAL" || normalized === "STRONG_SELL"
      ? "sell"
      : normalized === "HOLD" || normalized === "NEUTRAL" || normalized === "WARNING"
      ? "hold"
      : "muted";
  return <Badge variant={variant}>{normalized}</Badge>;
}
