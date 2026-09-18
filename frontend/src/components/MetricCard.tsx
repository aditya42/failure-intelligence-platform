import type { ReactNode } from "react";

type Props = {
  label: string;
  value: string | number;
  note: string;
  icon: ReactNode;
};

export function MetricCard({ label, value, note, icon }: Props) {
  return (
    <div className="metric-card">
      <div className="metric-icon">{icon}</div>
      <div>
        <div className="metric-label">{label}</div>
        <div className="metric-value">{value}</div>
        <div className="metric-note">{note}</div>
      </div>
    </div>
  );
}
