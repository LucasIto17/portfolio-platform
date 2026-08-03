import type { ReactNode } from "react";
import { qualityLabel } from "../lib/format";

export function QualityBadge({ status }: { status: string }) {
  return <span className={`badge badge-${status}`}>{qualityLabel(status)}</span>;
}

export function Banner({
  kind,
  children,
}: {
  kind: "warning" | "error" | "info";
  children: ReactNode;
}) {
  return <div className={`banner banner-${kind}`}>{children}</div>;
}

export function StatCard({
  label,
  value,
  tone,
  tooltip,
}: {
  label: string;
  value: ReactNode;
  tone?: "positive" | "negative";
  tooltip?: string;
}) {
  return (
    <div className="stat">
      <div className="stat-label" title={tooltip}>
        {tooltip ? <span className="help-tooltip">{label}</span> : label}
      </div>
      <div className={`stat-value${tone ? ` ${tone}` : ""}`}>{value}</div>
    </div>
  );
}

export function EmptyState({ title, description }: { title: string; description?: string }) {
  return (
    <div className="empty-state">
      <h3>{title}</h3>
      {description && <p>{description}</p>}
    </div>
  );
}

export function Skeleton({ height = "1rem", width = "100%" }: { height?: string; width?: string }) {
  return <div className="skeleton" style={{ height, width }} />;
}

export function PageHeader({ title, description }: { title: string; description?: string }) {
  return (
    <div style={{ marginBottom: "1.25rem" }}>
      <h1>{title}</h1>
      {description && <p className="text-muted">{description}</p>}
    </div>
  );
}
