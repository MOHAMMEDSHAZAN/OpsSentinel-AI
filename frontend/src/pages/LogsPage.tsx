import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, Lock, Search } from "lucide-react";
import { ChartCard, OrgRequiredBanner, PageHeader, StatusPill } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { LogEntry } from "../types/api";

export function LogsPage() {
  const { activeOrg } = useAuth();
  const [search, setSearch] = useState("");
  const [level, setLevel] = useState("");
  const [serviceFilter, setServiceFilter] = useState("");
  const [traceId, setTraceId] = useState("");
  const [deduplicate, setDeduplicate] = useState(false);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const logsQuery = useQuery({
    queryKey: ["logs", activeOrg?.id, search, level, serviceFilter, traceId, deduplicate],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "150" });
      if (search.trim()) params.set("search", search.trim());
      if (level) params.set("level", level);
      if (serviceFilter.trim()) params.set("service_name", serviceFilter.trim());
      if (traceId.trim()) params.set("trace_id", traceId.trim());
      if (deduplicate) params.set("deduplicate", "true");
      return apiRequest<LogEntry[]>(
        `/organizations/${activeOrg!.id}/observability/logs?${params.toString()}`
      );
    },
    enabled: Boolean(activeOrg),
  });

  if (!activeOrg) {
    return <OrgRequiredBanner />;
  }

  const logs = logsQuery.data ?? [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Centralized Logs Explorer"
        subtitle="Structured log stream with trace correlation, fingerprint deduplication, and automatic credential redaction"
        badge={
          <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-xs font-medium text-[#34D399]">
            <Lock className="w-3 h-3" /> Redaction Active
          </span>
        }
      />

      <div className="ops-card p-4 flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 absolute left-3 top-2.5 text-[#94A3B8]" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search log messages..."
            className="ops-input w-full pl-9 text-xs"
          />
        </div>
        <input
          type="text"
          value={serviceFilter}
          onChange={(e) => setServiceFilter(e.target.value)}
          placeholder="Service filter..."
          className="ops-input w-40 text-xs"
        />
        <select
          value={level}
          onChange={(e) => setLevel(e.target.value)}
          aria-label="Severity filter"
          className="ops-input text-xs"
        >
          <option value="">All Severities</option>
          <option value="INFO">INFO</option>
          <option value="WARNING">WARNING</option>
          <option value="ERROR">ERROR</option>
          <option value="CRITICAL">CRITICAL</option>
        </select>
        <input
          type="text"
          value={traceId}
          onChange={(e) => setTraceId(e.target.value)}
          placeholder="Trace ID..."
          className="ops-input w-44 font-mono text-xs"
        />
        <label className="inline-flex items-center gap-2 text-xs text-[#CBD5E1] cursor-pointer">
          <input
            type="checkbox"
            checked={deduplicate}
            onChange={(e) => setDeduplicate(e.target.checked)}
            className="rounded border-[#263449]"
          />
          Deduplicate fingerprints
        </label>
      </div>

      <ChartCard title="Log Stream" subtitle={`${logs.length} matching records`}>
        {logs.length === 0 ? (
          <p className="text-xs text-[#94A3B8] py-8 text-center">No logs match the current filters.</p>
        ) : (
          <div className="divide-y divide-[#263449] font-mono text-xs">
            {logs.map((entry) => {
              const isOpen = expandedId === entry.id;
              return (
                <div key={entry.id} className="py-2.5">
                  <button
                    type="button"
                    onClick={() => setExpandedId(isOpen ? null : entry.id)}
                    className="w-full text-left flex flex-wrap items-center gap-2.5 hover:bg-[#172539]/60 px-2 py-1 rounded"
                  >
                    {isOpen ? (
                      <ChevronDown className="w-3.5 h-3.5 text-[#94A3B8] shrink-0" />
                    ) : (
                      <ChevronRight className="w-3.5 h-3.5 text-[#94A3B8] shrink-0" />
                    )}
                    <span className="text-[#94A3B8] tabular-nums shrink-0">
                      {new Date(entry.created_at).toLocaleTimeString()}
                    </span>
                    <StatusPill label={entry.level} />
                    <span className="text-[#38BDF8] shrink-0">{entry.service_name}</span>
                    <span className="text-[#F8FAFC] flex-1 truncate">{entry.message}</span>
                  </button>
                  {isOpen && (
                    <div className="mt-2 ml-6 ops-elevated p-3 space-y-1 text-[11px] text-[#CBD5E1]">
                      <div>Trace ID: {entry.trace_id ?? "N/A"}</div>
                      <div>Fingerprint: {entry.fingerprint}</div>
                      <div>Metadata: {entry.metadata_json || "{}"}</div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </ChartCard>
    </div>
  );
}
