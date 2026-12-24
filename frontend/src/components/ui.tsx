import type { ReactNode } from "react";
import { AlertCircle, Building2, CheckCircle2, Info, Loader2, ShieldAlert, X } from "lucide-react";

export function PageHeader({
  title,
  subtitle,
  badge,
  actions,
}: {
  title: string;
  subtitle?: string;
  badge?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between border-b border-[var(--ops-border)] pb-4">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-xl sm:text-2xl font-semibold tracking-tight text-[var(--ops-text-primary)]">
            {title}
          </h1>
          {badge}
        </div>
        {subtitle && (
          <p className="mt-1 text-sm text-[var(--ops-text-muted)]">{subtitle}</p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2 shrink-0">{actions}</div>}
    </div>
  );
}

export type Tone = "neutral" | "accent" | "success" | "warning" | "critical" | "info";

const TONE_CLASSES: Record<Tone, string> = {
  neutral: "bg-slate-500/10 text-[var(--ops-text-secondary)] border-slate-500/25",
  accent: "bg-sky-500/10 text-sky-600 dark:text-[#38BDF8] border-sky-500/30",
  success: "bg-emerald-500/10 text-emerald-600 dark:text-[#34D399] border-emerald-500/30",
  warning: "bg-amber-500/10 text-amber-600 dark:text-[#FBBF24] border-amber-500/30",
  critical: "bg-rose-500/10 text-rose-600 dark:text-[#F87171] border-rose-500/30",
  info: "bg-blue-500/10 text-blue-600 dark:text-[#60A5FA] border-blue-500/30",
};

export function toneFromStatus(status: string): Tone {
  const s = status.toLowerCase();
  if (
    ["healthy", "ok", "succeeded", "passed", "resolved", "closed", "compliant", "active", "approved", "low"].includes(s)
  ) {
    return "success";
  }
  if (
    ["degraded", "warning", "moderate", "awaiting_approval", "investigating", "acknowledged", "medium", "partial", "simulation"].includes(s)
  ) {
    return "warning";
  }
  if (
    ["unhealthy", "critical", "failed", "p1", "high", "violated", "open", "emergency_stopped", "rejected"].includes(s)
  ) {
    return "critical";
  }
  if (["info", "informational", "advisory", "detected", "monitoring", "running"].includes(s)) {
    return "info";
  }
  return "neutral";
}

export function StatusPill({
  label,
  tone,
}: {
  label: string;
  tone?: Tone;
}) {
  const resolved = tone ?? toneFromStatus(label);
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${TONE_CLASSES[resolved]}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {label.replace(/_/g, " ")}
    </span>
  );
}

export function MetricCard({
  label,
  value,
  subtext,
  icon,
  tone = "accent",
  simulated = false,
}: {
  label: string;
  value: string | number;
  subtext?: string;
  icon?: ReactNode;
  tone?: Tone;
  simulated?: boolean;
}) {
  const iconBg: Record<Tone, string> = {
    neutral: "bg-slate-500/15 text-slate-400",
    accent: "bg-sky-500/15 text-[#38BDF8]",
    success: "bg-emerald-500/15 text-[#34D399]",
    warning: "bg-amber-500/15 text-[#FBBF24]",
    critical: "bg-rose-500/15 text-[#F87171]",
    info: "bg-blue-500/15 text-[#60A5FA]",
  };
  return (
    <div className="ops-card p-4 transition-colors hover:border-sky-500/40">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-xs font-medium uppercase tracking-wider text-[var(--ops-text-muted)]">
              {label}
            </span>
            {simulated && (
              <span className="rounded border border-sky-500/30 bg-sky-500/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-[#38BDF8]">
                DEMO DATA
              </span>
            )}
          </div>
          <div className="mt-2 text-2xl font-semibold tracking-tight tabular-nums text-[var(--ops-text-primary)]">
            {value}
          </div>
          {subtext && (
            <div className="mt-1 text-xs text-[var(--ops-text-muted)] truncate">{subtext}</div>
          )}
        </div>
        {icon && (
          <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${iconBg[tone]}`}>
            {icon}
          </div>
        )}
      </div>
    </div>
  );
}

export function ChartCard({
  title,
  subtitle,
  right,
  children,
  className = "",
}: {
  title: string;
  subtitle?: string;
  right?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`ops-card p-4 sm:p-5 ${className}`}>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-[var(--ops-text-primary)]">{title}</h2>
          {subtitle && (
            <p className="mt-0.5 text-xs text-[var(--ops-text-muted)]">{subtitle}</p>
          )}
        </div>
        {right && <div className="flex items-center gap-2">{right}</div>}
      </div>
      {children}
    </section>
  );
}

export function EmptyState({
  title,
  description,
  action,
  icon,
}: {
  title: string;
  description: string;
  action?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div className="ops-card flex flex-col items-center justify-center px-6 py-12 text-center">
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-sky-500/10 text-[#38BDF8]">
        {icon ?? <Info className="h-5 w-5" />}
      </div>
      <h3 className="text-sm font-semibold text-[var(--ops-text-primary)]">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-[var(--ops-text-muted)]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function LoadingState({ label = "Loading operational telemetry..." }: { label?: string }) {
  return (
    <div className="ops-card flex items-center justify-center gap-2.5 px-6 py-12 text-sm text-[var(--ops-text-muted)]">
      <Loader2 className="h-4 w-4 animate-spin text-[#38BDF8]" />
      <span>{label}</span>
    </div>
  );
}

export function OrgRequiredBanner() {
  return (
    <EmptyState
      icon={<Building2 className="h-5 w-5" />}
      title="Select an organization first"
      description="Multi-tenant isolation is active. Choose or create an organization in the top bar or Organizations page to view telemetry and operational records."
    />
  );
}

export function EvidencePanel({
  title = "Supporting Evidence",
  items,
  distinction,
}: {
  title?: string;
  items: { label: string; value: string; kind?: "confirmed" | "inferred" | "simulated" }[];
  distinction?: string;
}) {
  return (
    <div className="ops-elevated p-3.5 space-y-2">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-[var(--ops-text-secondary)]">
          {title}
        </span>
        {distinction && (
          <span className="text-[11px] text-[var(--ops-text-muted)]">{distinction}</span>
        )}
      </div>
      <div className="space-y-1.5">
        {items.map((item, idx) => (
          <div
            key={idx}
            className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-[var(--ops-bg-card)] px-2.5 py-1.5 text-xs border border-[var(--ops-border)]"
          >
            <span className="flex items-center gap-1.5 text-[var(--ops-text-secondary)]">
              {item.kind === "confirmed" && <CheckCircle2 className="h-3.5 w-3.5 text-[#34D399]" />}
              {item.kind === "inferred" && <AlertCircle className="h-3.5 w-3.5 text-[#FBBF24]" />}
              {item.kind === "simulated" && <ShieldAlert className="h-3.5 w-3.5 text-[#60A5FA]" />}
              {item.label}
            </span>
            <span className="font-mono text-[11px] text-[var(--ops-text-primary)] tabular-nums">
              {item.value}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function ModalDialog({
  open,
  title,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-4"
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div className="ops-card w-full max-w-lg p-5 shadow-2xl">
        <div className="mb-4 flex items-center justify-between border-b border-[var(--ops-border)] pb-3">
          <h3 className="text-base font-semibold text-[var(--ops-text-primary)]">{title}</h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1 text-[var(--ops-text-muted)] hover:bg-[var(--ops-bg-elevated)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
