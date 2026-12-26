interface StatusBadgeProps {
  status: string;
  size?: "sm" | "md";
}

const STYLE_MAP: Record<string, string> = {
  healthy: "bg-emerald-500/15 text-emerald-700 dark:text-[#34D399] border-emerald-500/30",
  ok: "bg-emerald-500/15 text-emerald-700 dark:text-[#34D399] border-emerald-500/30",
  passed: "bg-emerald-500/15 text-emerald-700 dark:text-[#34D399] border-emerald-500/30",
  succeeded: "bg-emerald-500/15 text-emerald-700 dark:text-[#34D399] border-emerald-500/30",
  compliant: "bg-emerald-500/15 text-emerald-700 dark:text-[#34D399] border-emerald-500/30",
  resolved: "bg-emerald-500/15 text-emerald-700 dark:text-[#34D399] border-emerald-500/30",
  approved: "bg-emerald-500/15 text-emerald-700 dark:text-[#34D399] border-emerald-500/30",
  degraded: "bg-amber-500/15 text-amber-700 dark:text-[#FBBF24] border-amber-500/30",
  warning: "bg-amber-500/15 text-amber-700 dark:text-[#FBBF24] border-amber-500/30",
  high: "bg-amber-500/15 text-amber-700 dark:text-[#FBBF24] border-amber-500/30",
  p2: "bg-amber-500/15 text-amber-700 dark:text-[#FBBF24] border-amber-500/30",
  flaky: "bg-amber-500/15 text-amber-700 dark:text-[#FBBF24] border-amber-500/30",
  at_risk: "bg-amber-500/15 text-amber-700 dark:text-[#FBBF24] border-amber-500/30",
  unhealthy: "bg-rose-500/15 text-rose-700 dark:text-[#F87171] border-rose-500/30",
  critical: "bg-rose-500/15 text-rose-700 dark:text-[#F87171] border-rose-500/30",
  failed: "bg-rose-500/15 text-rose-700 dark:text-[#F87171] border-rose-500/30",
  error: "bg-rose-500/15 text-rose-700 dark:text-[#F87171] border-rose-500/30",
  p1: "bg-rose-500/15 text-rose-700 dark:text-[#F87171] border-rose-500/30",
  breached: "bg-rose-500/15 text-rose-700 dark:text-[#F87171] border-rose-500/30",
  info: "bg-sky-500/15 text-sky-700 dark:text-[#60A5FA] border-sky-500/30",
  simulated: "bg-indigo-500/15 text-indigo-700 dark:text-[#818CF8] border-indigo-500/30",
  demo: "bg-indigo-500/15 text-indigo-700 dark:text-[#818CF8] border-indigo-500/30",
};

export function StatusBadge({ status, size = "sm" }: StatusBadgeProps) {
  const normalized = status.toLowerCase();
  const cls =
    STYLE_MAP[normalized] ??
    "bg-slate-500/15 text-slate-700 dark:text-[#CBD5E1] border-slate-500/30";
  const pad = size === "sm" ? "px-2 py-0.5 text-[11px]" : "px-2.5 py-1 text-xs";
  return (
    <span className={`inline-flex items-center rounded-md border font-medium ${pad} ${cls}`}>
      {status}
    </span>
  );
}
