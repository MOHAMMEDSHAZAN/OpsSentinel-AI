import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Cpu, Database, HardDrive, Play, RefreshCw, RotateCcw, XCircle } from "lucide-react";
import {
  ChartCard,
  EmptyState,
  LoadingState,
  OrgRequiredBanner,
  PageHeader,
  StatusPill,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";

interface HealthSummary {
  database: { status: string; latency_ms: number };
  cache: { backend: string; hits: number; misses: number; hit_rate_pct: number };
  process: { memory_rss_mb: number; cpu_percent: number; pid: number };
  queue: { pending: number; running: number; failed_or_dead_letter: number };
  workers: Array<{
    worker_id: string;
    hostname: string;
    status: string;
    processed_count: number;
    failed_count: number;
    last_heartbeat_at: string;
  }>;
  storage: { metrics_rows: number; logs_rows: number; trace_spans_rows: number };
  integrations_configured: number;
  integrations_connected: number;
}

interface BackgroundJobRow {
  id: string;
  job_type: string;
  status: string;
  progress_pct: number;
  attempts: number;
  max_attempts: number;
  error_message: string | null;
  worker_id: string | null;
  created_at: string;
}

interface RetentionRow {
  id: string;
  policy_name: string;
  records_deleted: number;
  duration_ms: number;
  executed_by: string;
  executed_at: string;
}

function jobTone(status: string): "success" | "warning" | "critical" | "info" | "neutral" {
  if (status === "completed") return "success";
  if (status === "pending" || status === "running") return "info";
  if (status === "cancelled") return "warning";
  return "critical";
}

export function SystemHealthPage() {
  const { activeOrg } = useAuth();
  const qc = useQueryClient();
  const [jobType, setJobType] = useState("telemetry_aggregate");

  const summaryQuery = useQuery<HealthSummary>({
    queryKey: ["platform-health", activeOrg?.id],
    queryFn: () => apiRequest(`/organizations/${activeOrg!.id}/platform/health-summary`),
    enabled: Boolean(activeOrg),
  });

  const jobsQuery = useQuery<BackgroundJobRow[]>({
    queryKey: ["platform-jobs", activeOrg?.id],
    queryFn: () => apiRequest(`/organizations/${activeOrg!.id}/platform/jobs`),
    enabled: Boolean(activeOrg),
  });

  const retentionQuery = useQuery<RetentionRow[]>({
    queryKey: ["platform-retention", activeOrg?.id],
    queryFn: () => apiRequest(`/organizations/${activeOrg!.id}/platform/retention/history`),
    enabled: Boolean(activeOrg),
  });

  const invalidateAll = () => {
    void qc.invalidateQueries({ queryKey: ["platform-health", activeOrg?.id] });
    void qc.invalidateQueries({ queryKey: ["platform-jobs", activeOrg?.id] });
    void qc.invalidateQueries({ queryKey: ["platform-retention", activeOrg?.id] });
  };

  const enqueueMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/organizations/${activeOrg!.id}/platform/jobs`, {
        method: "POST",
        body: JSON.stringify({ job_type: jobType }),
      }),
    onSuccess: invalidateAll,
  });

  const processNextMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/organizations/${activeOrg!.id}/platform/jobs/process-next`, { method: "POST" }),
    onSuccess: invalidateAll,
  });

  const cancelMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/organizations/${activeOrg!.id}/platform/jobs/${id}/cancel`, { method: "POST" }),
    onSuccess: invalidateAll,
  });

  const retryMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/organizations/${activeOrg!.id}/platform/jobs/${id}/retry`, { method: "POST" }),
    onSuccess: invalidateAll,
  });

  if (!activeOrg) {
    return <OrgRequiredBanner />;
  }

  const s = summaryQuery.data;

  return (
    <div className="space-y-6">
      <PageHeader
        title="System Health & Performance Center"
        subtitle="Self-observability for API process, database, cache hit ratio, background workers, and retention"
        badge={<StatusPill label="self-observability" tone="info" />}
        actions={
          <button type="button" onClick={invalidateAll} className="ops-btn-secondary text-xs">
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        }
      />

      {summaryQuery.isLoading || !s ? (
        <LoadingState label="Collecting platform telemetry..." />
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <div className="ops-card p-4 space-y-1.5">
              <div className="flex items-center justify-between text-xs text-[#64748B] dark:text-[#94A3B8]">
                <span className="flex items-center gap-1.5"><Database className="w-3.5 h-3.5 text-[#38BDF8]" /> Database</span>
                <StatusPill label={s.database.status} tone={s.database.status === "healthy" ? "success" : "critical"} />
              </div>
              <div className="text-2xl font-bold tabular-nums">{s.database.latency_ms} ms</div>
              <div className="text-[11px] text-[#64748B] dark:text-[#94A3B8]">SELECT 1 round-trip</div>
            </div>

            <div className="ops-card p-4 space-y-1.5">
              <div className="flex items-center justify-between text-xs text-[#64748B] dark:text-[#94A3B8]">
                <span className="flex items-center gap-1.5"><Activity className="w-3.5 h-3.5 text-[#38BDF8]" /> Cache Layer</span>
                <StatusPill label={s.cache.backend} tone={s.cache.backend === "redis" ? "success" : "info"} />
              </div>
              <div className="text-2xl font-bold tabular-nums">{s.cache.hit_rate_pct}%</div>
              <div className="text-[11px] text-[#64748B] dark:text-[#94A3B8]">
                {s.cache.hits} hits / {s.cache.misses} misses
              </div>
            </div>

            <div className="ops-card p-4 space-y-1.5">
              <div className="flex items-center justify-between text-xs text-[#64748B] dark:text-[#94A3B8]">
                <span className="flex items-center gap-1.5"><Cpu className="w-3.5 h-3.5 text-[#38BDF8]" /> API Process</span>
                <StatusPill label={`PID ${s.process.pid}`} tone="neutral" />
              </div>
              <div className="text-2xl font-bold tabular-nums">{s.process.memory_rss_mb} MB</div>
              <div className="text-[11px] text-[#64748B] dark:text-[#94A3B8]">CPU {s.process.cpu_percent}%</div>
            </div>

            <div className="ops-card p-4 space-y-1.5">
              <div className="flex items-center justify-between text-xs text-[#64748B] dark:text-[#94A3B8]">
                <span className="flex items-center gap-1.5"><HardDrive className="w-3.5 h-3.5 text-[#38BDF8]" /> Queue & Storage</span>
                <StatusPill label={`${s.workers.length} worker(s)`} tone="info" />
              </div>
              <div className="text-2xl font-bold tabular-nums">{s.queue.pending} pending</div>
              <div className="text-[11px] text-[#64748B] dark:text-[#94A3B8]">
                {s.storage.metrics_rows} metrics • {s.storage.logs_rows} logs • {s.storage.trace_spans_rows} spans
              </div>
            </div>
          </div>

          <ChartCard
            title="Distributed Background Jobs"
            subtitle="Tenant-isolated queue with idempotency, exponential retries, and dead-letter handling"
            right={
              <div className="flex items-center gap-2">
                <select
                  aria-label="Background job type"
                  value={jobType}
                  onChange={(e) => setJobType(e.target.value)}
                  className="ops-input py-1 px-2 text-xs"
                >
                  <option value="telemetry_aggregate">telemetry_aggregate</option>
                  <option value="retention_prune">retention_prune</option>
                  <option value="report_generate">report_generate</option>
                </select>
                <button
                  type="button"
                  onClick={() => enqueueMutation.mutate()}
                  disabled={enqueueMutation.isPending}
                  className="ops-btn-primary text-xs py-1 px-2.5"
                >
                  Enqueue
                </button>
                <button
                  type="button"
                  onClick={() => processNextMutation.mutate()}
                  disabled={processNextMutation.isPending}
                  className="ops-btn-secondary text-xs py-1 px-2.5"
                >
                  <Play className="w-3 h-3" />
                  Run Next
                </button>
              </div>
            }
          >
            {(jobsQuery.data ?? []).length === 0 ? (
              <EmptyState title="No background jobs" description="Enqueue a job above to inspect worker execution and retries." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left border-b border-[#E2E8F0] dark:border-[#263449] text-[#64748B] dark:text-[#94A3B8]">
                      <th className="py-2 pr-3">Job Type</th>
                      <th className="py-2 pr-3">Status</th>
                      <th className="py-2 pr-3">Progress</th>
                      <th className="py-2 pr-3">Attempts</th>
                      <th className="py-2 pr-3">Worker</th>
                      <th className="py-2">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(jobsQuery.data ?? []).slice(0, 20).map((job) => (
                      <tr key={job.id} className="border-b border-[#E2E8F0]/60 dark:border-[#263449]/60">
                        <td className="py-2 pr-3 font-medium">{job.job_type}</td>
                        <td className="py-2 pr-3"><StatusPill label={job.status} tone={jobTone(job.status)} /></td>
                        <td className="py-2 pr-3 tabular-nums">{job.progress_pct}%</td>
                        <td className="py-2 pr-3 tabular-nums">{job.attempts}/{job.max_attempts}</td>
                        <td className="py-2 pr-3 font-mono text-[11px]">{job.worker_id ?? "-"}</td>
                        <td className="py-2 flex items-center gap-2">
                          {job.status === "pending" && (
                            <button
                              type="button"
                              onClick={() => cancelMutation.mutate(job.id)}
                              className="inline-flex items-center gap-1 text-[#FBBF24] hover:underline"
                            >
                              <XCircle className="w-3 h-3" />
                              Cancel
                            </button>
                          )}
                          {(job.status === "failed" || job.status === "dead_letter" || job.status === "cancelled") && (
                            <button
                              type="button"
                              onClick={() => retryMutation.mutate(job.id)}
                              className="inline-flex items-center gap-1 text-[#38BDF8] hover:underline"
                            >
                              <RotateCcw className="w-3 h-3" />
                              Retry
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </ChartCard>

          {(retentionQuery.data ?? []).length > 0 && (
            <ChartCard title="Retention Execution History" subtitle="Recorded telemetry & workspace cleanup runs">
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left border-b border-[#E2E8F0] dark:border-[#263449] text-[#64748B] dark:text-[#94A3B8]">
                      <th className="py-2 pr-3">Policy</th>
                      <th className="py-2 pr-3">Records Deleted</th>
                      <th className="py-2 pr-3">Duration</th>
                      <th className="py-2">Executed At</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(retentionQuery.data ?? []).map((r) => (
                      <tr key={r.id} className="border-b border-[#E2E8F0]/60 dark:border-[#263449]/60">
                        <td className="py-2 pr-3 font-medium">{r.policy_name}</td>
                        <td className="py-2 pr-3 tabular-nums">{r.records_deleted}</td>
                        <td className="py-2 pr-3 tabular-nums">{r.duration_ms} ms</td>
                        <td className="py-2 font-mono text-[11px]">{r.executed_at.slice(0, 19).replace("T", " ")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </ChartCard>
          )}
        </>
      )}
    </div>
  );
}
