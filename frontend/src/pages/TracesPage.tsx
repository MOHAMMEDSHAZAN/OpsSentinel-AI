import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { GitCommitHorizontal } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { TraceSpan, TraceSummary } from "../types/api";

export function TracesPage() {
  const { activeOrg } = useAuth();
  const [selectedTraceId, setSelectedTraceId] = useState<string | null>(null);

  const tracesQuery = useQuery({
    queryKey: ["traces", activeOrg?.id],
    queryFn: () =>
      apiRequest<TraceSummary[]>(
        `/organizations/${activeOrg!.id}/observability/traces`
      ),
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
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const traces = tracesQuery.data ?? [];
  const spans = spansQuery.data ?? [];
  const maxSpanDuration = Math.max(1, ...spans.map((s) => s.duration_ms));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Distributed Trace Explorer</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Inspect OpenTelemetry spans across interconnected microservices.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-3">
          <h2 className="text-base font-semibold">Recent Traces</h2>
          {traces.length === 0 ? (
            <p className="text-sm text-slate-500">No traces recorded yet.</p>
          ) : (
            traces.map((t) => (
              <button
                key={t.trace_id}
                type="button"
                onClick={() => setSelectedTraceId(t.trace_id)}
                className={`w-full text-left p-3 rounded-lg border transition-colors ${
                  selectedTraceId === t.trace_id
                    ? "border-indigo-500 bg-indigo-500/10"
                    : "border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/50"
                }`}
              >
                <div className="flex items-center justify-between text-sm font-medium">
                  <span>
                    {t.root_service} • {t.root_operation}
                  </span>
                  <span
                    className={`text-xs px-2 py-0.5 rounded-full ${
                      t.has_errors
                        ? "bg-red-500/15 text-red-400"
                        : "bg-emerald-500/15 text-emerald-400"
                    }`}
                  >
                    {t.has_errors ? "ERROR" : "OK"}
                  </span>
                </div>
                <div className="text-xs text-slate-500 mt-1 font-mono">
                  {t.trace_id.slice(0, 16)}... • {t.span_count} spans • {t.total_duration_ms} ms
                </div>
              </button>
            ))
          )}
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-3">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <GitCommitHorizontal className="w-4 h-4 text-indigo-500" />
            Span Waterfall
          </h2>
          {!selectedTraceId ? (
            <p className="text-sm text-slate-500">Select a trace to inspect its spans.</p>
          ) : (
            <div className="space-y-3">
              {spans.map((span) => {
                const widthPct = Math.max(8, Math.round((span.duration_ms / maxSpanDuration) * 100));
                return (
                  <div key={span.id} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="font-medium">
                        {span.service_name} — {span.operation_name}
                      </span>
                      <span className="font-mono">
                        HTTP {span.status_code} • {span.duration_ms} ms
                      </span>
                    </div>
                    <div className="w-full h-2.5 rounded bg-slate-100 dark:bg-slate-800 overflow-hidden">
                      <div
                        className={`h-full rounded ${
                          span.is_error ? "bg-red-500" : "bg-indigo-500"
                        }`}
                        style={{ width: `${widthPct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
