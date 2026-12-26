export function LoadingState({ label = "Loading telemetry..." }: { label?: string }) {
  return (
    <div className="rounded-xl border border-[#E2E8F0] dark:border-[#263449] bg-[#FFFFFF] dark:bg-[#111C2E] p-6">
      <div className="flex items-center gap-3">
        <div className="h-4 w-4 animate-spin rounded-full border-2 border-[#38BDF8] border-t-transparent" />
        <span className="text-xs font-medium text-[#475569] dark:text-[#94A3B8]">{label}</span>
      </div>
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="h-16 rounded-lg bg-[#F8FAFC] dark:bg-[#172539] animate-pulse" />
        <div className="h-16 rounded-lg bg-[#F8FAFC] dark:bg-[#172539] animate-pulse" />
        <div className="h-16 rounded-lg bg-[#F8FAFC] dark:bg-[#172539] animate-pulse" />
      </div>
    </div>
  );
}
