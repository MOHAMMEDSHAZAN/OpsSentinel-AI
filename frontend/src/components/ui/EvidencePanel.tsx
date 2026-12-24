import type { ReactNode } from "react";

interface EvidencePanelProps {
  title: string;
  sourceLabel?: string;
  children: ReactNode;
}

export function EvidencePanel({ title, sourceLabel, children }: EvidencePanelProps) {
  return (
    <div className="rounded-lg border border-[#E2E8F0] dark:border-[#263449] bg-[#F8FAFC] dark:bg-[#172539] p-3">
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-[#0F172A] dark:text-[#F8FAFC]">{title}</span>
        {sourceLabel && (
          <span className="rounded bg-[#0284C7]/10 dark:bg-[#38BDF8]/15 px-1.5 py-0.5 text-[10px] font-medium text-[#0284C7] dark:text-[#38BDF8]">
            {sourceLabel}
          </span>
        )}
      </div>
      <div className="text-xs text-[#475569] dark:text-[#CBD5E1]">{children}</div>
    </div>
  );
}
