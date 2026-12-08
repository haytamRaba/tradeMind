import type { ReactNode } from "react";

export function KPICard({
  title,
  value,
  subtitle,
}: {
  title: string;
  value: string | number;
  subtitle?: ReactNode;
}) {
  return (
    <div className="kpi">
      <p className="kpi-title">{title}</p>
      <div className="kpi-value mono">{value}</div>
      {subtitle && <p className="kpi-sub">{subtitle}</p>}
    </div>
  );
}
