import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { GitCommitHorizontal } from "lucide-react";
import { ChartCard, EmptyState, OrgRequiredBanner, PageHeader, StatusPill } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { TraceSpan, TraceSummary } from "../types/api";

export function TracesPage() {
  const { activeOrg } = useAuth();
  const [selectedTraceId, setSelectedTraceId] = useState<string | null>(null);

  const tracesQuery = useQuery({
    queryKey: ["traces", activeOrg?.id],
    queryFn: () =>
      apiRequest<TraceSummary[]>(`/organizations/${activeOrg!.id}/observability/traces`),
    enabled: Boolean(activeOrg),
  });

  const spansQuery = useQuery({
    queryKey: ["trace-spans", activeOrg?.id, selectedTraceId],
    queryFn: () =>
      apiRequest<TraceSpan[]>(
        `/organizations/${activeOrg!.id}/observability/traces/${selectedTraceId}`
      ),
    enabled: Boolean(activeOrg && selectedTraceId),
  });

  if (!activeOrg) {
    return <OrgRequiredBanner />;
  }

  const traces = tracesQuery.data ?? [];
  const spans = spansQuery.data ?? [];
  const totalDuration = Math.max(1, spans.reduce((sum, s) => sum + s.duration_ms, 0));

  let runningOffset = 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Distributed Trace Explorer"
        subtitle="Inspect OpenTelemetry spans, cross-service latency waterfalls, and error propagation"
      />

      {traces.length === 0 ? (
        <EmptyState
          icon={<GitCommitHorizontal className="w-5 h-5" />}
          title="No distributed traces recorded"
          description="Generate demo mesh traffic in Infrastructure or ingest OpenTelemetry spans to inspect trace waterfalls."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <ChartCard
            className="lg:col-span-4"
            title="Recent Traces"
            subtitle={`${traces.length} traces available`}
          >
            <div className="space-y-2 max-h-[500px] overflow-y-auto pr-1">
              {traces.map((t) => (
                <button
                  key={t.trace_id}
                  type="button"
                  onClick={() => setSelectedTraceId(t.trace_id)}
                  className={`w-full text-left p-3 rounded-lg border transition-colors ${
                    selectedTraceId === t.trace_id
                      ? "border-[#38BDF8] bg-[#38BDF8]/10"
                      : "border-[#263449] bg-[#172539]/60 hover:border-[#38BDF8]/40"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs text-[#38BDF8] truncate">{t.trace_id}</span>
                    <StatusPill label={t.has_errors ? "failed" : "healthy"} />
                  </div>
                  <div className="mt-1.5 flex items-center justify-between text-[11px] text-[#94A3B8] tabular-nums">
                    <span>{t.span_count} spans</span>
                    <span>{t.total_duration_ms.toFixed(1)} ms</span>
                  </div>
                </button>
              ))}
            </div>
          </ChartCard>

          <ChartCard
            className="lg:col-span-8"
            title="Trace Waterfall"
            subtitle={selectedTraceId ? `Trace ID: ${selectedTraceId}` : "Select a trace from the left"}
          >
            {!selectedTraceId ? (
              <p className="text-xs text-[#94A3B8] py-12 text-center">
                Select a trace to render its span waterfall.
              </p>
            ) : spans.length === 0 ? (
              <p className="text-xs text-[#94A3B8] py-12 text-center">Loading spans...</p>
            ) : (
              <div className="space-y-2.5">
                {spans.map((span) => {
                  const leftPct = Math.min(85, (runningOffset / totalDuration) * 100);
                  const widthPct = Math.max(4, Math.min(100 - leftPct, (span.duration_ms / totalDuration) * 100));
                  runningOffset += span.duration_ms * 0.4;
                  const isErr = span.status_code >= 500;
                  return (
                    <div key={span.id} className="ops-elevated p-2.5 space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <div className="flex items-center gap-2 min-w-0">
                          <span className="rounded bg-[#111C2E] border border-[#263449] px-2 py-0.5 font-mono text-[11px] text-[#38BDF8]">
                            {span.service_name}
                          </span>
                          <span className="font-medium text-[#F8FAFC] truncate">{span.operation_name}</span>
                        </div>
                        <div className="flex items-center gap-2 tabular-nums">
                          <StatusPill label={isErr ? "critical" : "healthy"} />
                          <span className="font-mono text-[11px] text-[#CBD5E1]">
                            {span.duration_ms.toFixed(2)} ms
                          </span>
                        </div>
                      </div>
                      <div className="h-2.5 w-full rounded-full bg-[#0B1120] relative overflow-hidden">
                        <div
                          className={`h-full rounded-full ${isErr ? "bg-[#F87171]" : "bg-[#38BDF8]"}`}
                          style={{ marginLeft: `${leftPct}%`, width: `${widthPct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </ChartCard>
        </div>
      )}
    </div>
  );
}
