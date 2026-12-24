import type { ReactNode } from "react";
import { Inbox } from "lucide-react";

interface EmptyStateProps {
  title: string;
  description: string;
  action?: ReactNode;
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="rounded-xl border border-dashed border-[#E2E8F0] dark:border-[#263449] bg-[#FFFFFF] dark:bg-[#111C2E]/60 p-8 text-center">
      <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-lg bg-[#F8FAFC] dark:bg-[#172539] text-[#0284C7] dark:text-[#38BDF8]">
        <Inbox className="h-5 w-5" />
      </div>
      <h3 className="text-sm font-semibold text-[#0F172A] dark:text-[#F8FAFC]">{title}</h3>
      <p className="mx-auto mt-1 max-w-md text-xs text-[#475569] dark:text-[#94A3B8]">
        {description}
      </p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
