interface StatCardProps {
  title: string;
  value: string | number;
  change?: string;
  changeVariant?: "buy" | "sell" | "hold";
  subtitle?: string;
}

export function StatCard({
  title,
  value,
  change,
  changeVariant,
  subtitle,
}: StatCardProps) {
  return (
    <div className="kpi">
      <p className="kpi-title">{title}</p>
      <div className="kpi-value mono tabular-nums">{value}</div>
      {change && (
        <span
          className={`text-xs font-medium ${
            changeVariant === "buy"
              ? "text-buy"
              : changeVariant === "sell"
              ? "text-sell"
              : "text-muted"
          }`}
        >
          {change}
        </span>
      )}
      {subtitle && <p className="kpi-sub">{subtitle}</p>}
    </div>
  );
}
