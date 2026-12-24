import type { ReactNode } from "react";

interface ChartCardProps {
  title: string;
  subtitle?: string;
  rightSlot?: ReactNode;
  children: ReactNode;
  className?: string;
}

export function ChartCard({ title, subtitle, rightSlot, children, className = "" }: ChartCardProps) {
  return (
    <section
      className={`rounded-xl border border-[#E2E8F0] dark:border-[#263449] bg-[#FFFFFF] dark:bg-[#111C2E] p-4 ${className}`}
    >
      <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-[#0F172A] dark:text-[#F8FAFC]">{title}</h3>
          {subtitle && (
            <p className="text-xs text-[#475569] dark:text-[#94A3B8]">{subtitle}</p>
          )}
        </div>
        {rightSlot}
      </div>
      {children}
    </section>
  );
}
