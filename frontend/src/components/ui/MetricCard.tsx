import type { ReactNode } from "react";

interface MetricCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon?: ReactNode;
  tone?: "default" | "success" | "warning" | "critical" | "info";
  badge?: string;
}

const TONE_MAP: Record<NonNullable<MetricCardProps["tone"]>, string> = {
  default: "text-[#0284C7] dark:text-[#38BDF8]",
  success: "text-emerald-600 dark:text-[#34D399]",
  warning: "text-amber-600 dark:text-[#FBBF24]",
  critical: "text-rose-600 dark:text-[#F87171]",
  info: "text-sky-600 dark:text-[#60A5FA]",
};

export function MetricCard({
  title,
  value,
  subtitle,
  icon,
  tone = "default",
  badge,
}: MetricCardProps) {
  return (
    <div className="rounded-xl border border-[#E2E8F0] dark:border-[#263449] bg-[#FFFFFF] dark:bg-[#111C2E] p-4 transition-colors hover:border-[#0284C7]/40 dark:hover:border-[#38BDF8]/40">
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium uppercase tracking-wider text-[#475569] dark:text-[#94A3B8]">
          {title}
        </span>
        {icon && <span className={TONE_MAP[tone]}>{icon}</span>}
      </div>
      <div className="mt-2 flex items-baseline justify-between gap-2">
        <span className={`text-2xl font-semibold tabular-nums tracking-tight ${TONE_MAP[tone] === TONE_MAP.default ? "text-[#0F172A] dark:text-[#F8FAFC]" : TONE_MAP[tone]}`}>
          {value}
        </span>
        {badge && (
          <span className="rounded-md border border-[#E2E8F0] dark:border-[#263449] bg-[#F8FAFC] dark:bg-[#172539] px-2 py-0.5 text-[11px] font-medium text-[#475569] dark:text-[#CBD5E1]">
            {badge}
          </span>
        )}
      </div>
      {subtitle && (
        <p className="mt-1 text-xs text-[#475569] dark:text-[#94A3B8] truncate">{subtitle}</p>
      )}
    </div>
  );
}
