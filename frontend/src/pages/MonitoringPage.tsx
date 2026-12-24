import { FormEvent, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Pause, Play, Plus, RefreshCw } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChartCard, MetricCard, OrgRequiredBanner, PageHeader, StatusPill } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiRequest } from "../lib/api";
import type { HealthCheckResult, MonitoringTarget, ServiceItem } from "../types/api";

interface MetricPoint {
  id: string;
  service_name: string;
  metric_name: string;
  value: number;
  recorded_at: string;
}

export function MonitoringPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [serviceId, setServiceId] = useState("");
  const [name, setName] = useState("");
  const [targetUrl, setTargetUrl] = useState("http://localhost:8000/api/v1/health");
  const [isDemoTarget, setIsDemoTarget] = useState(true);
  const [latencyThreshold, setLatencyThreshold] = useState(500);
  const [rangeMinutes, setRangeMinutes] = useState(60);
  const [serviceFilter, setServiceFilter] = useState("");
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastCheck, setLastCheck] = useState<HealthCheckResult | null>(null);

  const servicesQuery = useQuery({
    queryKey: ["services", activeOrg?.id],
    queryFn: () => apiRequest<ServiceItem[]>(`/organizations/${activeOrg!.id}/services`),
    enabled: Boolean(activeOrg),
  });

  const targetsQuery = useQuery({
    queryKey: ["targets", activeOrg?.id],
    queryFn: () =>
      apiRequest<MonitoringTarget[]>(`/organizations/${activeOrg!.id}/monitoring-targets`),
    enabled: Boolean(activeOrg),
  });

  const metricsQuery = useQuery({
    queryKey: ["live-metrics", activeOrg?.id, rangeMinutes, serviceFilter],
    queryFn: () => {
      const params = new URLSearchParams({ minutes: String(rangeMinutes), limit: "200" });
      if (serviceFilter) params.set("service_name", serviceFilter);
      return apiRequest<MetricPoint[]>(
        `/organizations/${activeOrg!.id}/observability/metrics?${params.toString()}`
      );
    },
    enabled: Boolean(activeOrg),
    refetchInterval: autoRefresh ? 10000 : false,
  });

  const infraQuery = useQuery({
    queryKey: ["live-infra", activeOrg?.id],
    queryFn: () =>
      apiRequest<Array<{ cpu_percent: number; memory_percent: number; disk_percent: number }>>(
        `/organizations/${activeOrg!.id}/observability/infrastructure`
      ),
    enabled: Boolean(activeOrg),
    refetchInterval: autoRefresh ? 10000 : false,
  });

  const createTargetMutation = useMutation({
    mutationFn: () =>
      apiRequest<MonitoringTarget>(`/organizations/${activeOrg!.id}/monitoring-targets`, {
        method: "POST",
        body: JSON.stringify({
          service_id: serviceId,
          name,
          target_url: targetUrl,
          is_demo_target: isDemoTarget,
          interval_seconds: 60,
          latency_threshold_ms: latencyThreshold,
        }),
      }),
    onSuccess: () => {
      setName("");
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["targets", activeOrg?.id] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Failed to register target"),
  });

  const runCheckMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest<HealthCheckResult>(
        `/organizations/${activeOrg!.id}/monitoring-targets/${id}/check`,
        { method: "POST" }
      ),
    onSuccess: (res) => {
      setLastCheck(res);
      void queryClient.invalidateQueries({ queryKey: ["targets", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["services", activeOrg?.id] });
    },
  });

  const togglePauseMutation = useMutation({
    mutationFn: ({ id, paused }: { id: string; paused: boolean }) =>
      apiRequest<MonitoringTarget>(
        `/organizations/${activeOrg!.id}/monitoring-targets/${id}/${paused ? "resume" : "pause"}`,
        { method: "POST" }
      ),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["targets", activeOrg?.id] }),
  });

  const metrics = metricsQuery.data ?? [];
  const infra: Array<{ cpu_percent: number; memory_percent: number; disk_percent: number }> =
    infraQuery.data ?? [];
  const services = servicesQuery.data ?? [];
  const targets = targetsQuery.data ?? [];

  const latencies = metrics.filter((m) => m.metric_name.includes("latency")).map((m) => m.value).sort((a, b) => a - b);
  const p95 = latencies.length ? latencies[Math.floor(latencies.length * 0.95)] : null;
  const p99 = latencies.length ? latencies[Math.floor(latencies.length * 0.99)] : null;
  const errorVals = metrics.filter((m) => m.metric_name.includes("error")).map((m) => m.value);
  const avgErr = errorVals.length ? errorVals.reduce((a, b) => a + b, 0) / errorVals.length : null;
  const rpsVals = metrics.filter((m) => m.metric_name.includes("throughput") || m.metric_name.includes("rps")).map((m) => m.value);
  const avgRps = rpsVals.length ? rpsVals.reduce((a, b) => a + b, 0) / rpsVals.length : null;

  const series = useMemo(() => {
    return [...metrics]
      .reverse()
      .slice(-30)
      .map((m) => ({
        time: new Date(m.recorded_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        value: Number(m.value.toFixed(2)),
      }));
  }, [metrics]);

  if (!activeOrg) {
    return <OrgRequiredBanner />;
  }

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!serviceId) return setError("Select a registered service first.");
    createTargetMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Live Monitoring & Observability"
        subtitle="Real-time host utilization, API p95/p99 latency, error rate, and SSRF-validated health probes"
        badge={<StatusPill label={autoRefresh ? "auto refresh 10s" : "manual"} tone={autoRefresh ? "success" : "info"} />}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={rangeMinutes}
              onChange={(e) => setRangeMinutes(Number(e.target.value))}
              aria-label="Time range"
              className="ops-input text-xs"
            >
              <option value={15}>Last 15m</option>
              <option value={60}>Last 1h</option>
              <option value={360}>Last 6h</option>
              <option value={1440}>Last 24h</option>
            </select>
            <select
              value={serviceFilter}
              onChange={(e) => setServiceFilter(e.target.value)}
              aria-label="Service filter"
              className="ops-input text-xs"
            >
              <option value="">All Services</option>
              {services.map((s) => (
                <option key={s.id} value={s.name}>{s.name}</option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => setAutoRefresh((v) => !v)}
              className="ops-btn-secondary text-xs"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${autoRefresh ? "animate-spin text-[#34D399]" : ""}`} />
              {autoRefresh ? "Pause Refresh" : "Auto Refresh"}
            </button>
          </div>
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          label="CPU / Memory / Disk"
          value={
            infra.length
              ? `${infra[0].cpu_percent.toFixed(0)}% / ${infra[0].memory_percent.toFixed(0)}% / ${infra[0].disk_percent.toFixed(0)}%`
              : "No Snapshot"
          }
          subtext="Collected via psutil"
          tone="info"
        />
        <MetricCard
          label="API p95 / p99 Latency"
          value={p95 != null && p99 != null ? `${p95.toFixed(1)} / ${p99.toFixed(1)} ms` : "Insufficient Data"}
          subtext={`${latencies.length} latency samples`}
          tone="accent"
        />
        <MetricCard
          label="Request Throughput"
          value={avgRps != null ? `${avgRps.toFixed(1)} req/s` : "Insufficient Data"}
          subtext="Average observed RPS"
          tone="success"
        />
        <MetricCard
          label="HTTP Error Rate"
          value={avgErr != null ? `${avgErr.toFixed(2)}%` : "Insufficient Data"}
          subtext="Average observed error ratio"
          tone={avgErr != null && avgErr > 5 ? "critical" : "success"}
        />
      </div>

      <ChartCard title="Live Telemetry Time Series" subtitle="Observed metric stream across selected window">
        <div className="h-60">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={series}>
              <CartesianGrid strokeDasharray="3 3" stroke="#263449" />
              <XAxis dataKey="time" tick={{ fontSize: 10, fill: "#94A3B8" }} />
              <YAxis tick={{ fontSize: 10, fill: "#94A3B8" }} />
              <Tooltip contentStyle={{ backgroundColor: "#111C2E", borderColor: "#263449", fontSize: 12 }} />
              <Line type="monotone" dataKey="value" stroke="#38BDF8" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </ChartCard>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <ChartCard className="lg:col-span-5" title="Register Monitoring Target" subtitle="SSRF-protected probe URL">
          {error && <div className="mb-3 rounded bg-rose-500/15 p-2 text-xs text-[#F87171]">{error}</div>}
          <form onSubmit={handleSubmit} className="space-y-2.5">
            <select
              value={serviceId}
              onChange={(e) => setServiceId(e.target.value)}
              className="ops-input w-full text-xs"
            >
              <option value="">Select service...</option>
              {services.map((s) => (
                <option key={s.id} value={s.id}>{s.name} ({s.environment})</option>
              ))}
            </select>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Probe name (e.g. Health Endpoint)"
              className="ops-input w-full text-xs"
              required
            />
            <input
              type="url"
              value={targetUrl}
              onChange={(e) => setTargetUrl(e.target.value)}
              className="ops-input w-full font-mono text-xs"
              required
            />
            <div className="flex items-center justify-between gap-2 text-xs">
              <label className="inline-flex items-center gap-2">
                <input type="checkbox" checked={isDemoTarget} onChange={(e) => setIsDemoTarget(e.target.checked)} />
                Local Demo Target
              </label>
              <input
                type="number"
                value={latencyThreshold}
                onChange={(e) => setLatencyThreshold(Number(e.target.value))}
                className="ops-input w-24 text-xs"
                min={10}
              />
            </div>
            <button type="submit" className="ops-btn-primary w-full text-xs">
              <Plus className="w-3.5 h-3.5" /> Add Probe Target
            </button>
          </form>
        </ChartCard>

        <ChartCard className="lg:col-span-7" title="Configured Health Probes" subtitle="Execute or pause monitoring checks">
          {lastCheck && (
            <div className="mb-3 ops-elevated p-2.5 text-xs flex items-center justify-between">
              <span>Last check: HTTP {lastCheck.status_code ?? "err"} ({(lastCheck.latency_ms ?? 0).toFixed(1)} ms)</span>
              <StatusPill label={lastCheck.status} />
            </div>
          )}
          <div className="space-y-2">
            {targets.map((t) => (
              <div key={t.id} className="ops-elevated p-3 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div>
                  <div className="font-semibold text-[#F8FAFC]">{t.name}</div>
                  <div className="font-mono text-[11px] text-[#94A3B8]">{t.target_url}</div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusPill label={t.is_paused ? "paused" : "active"} />
                  <button
                    type="button"
                    onClick={() => runCheckMutation.mutate(t.id)}
                    className="ops-btn-secondary py-1 px-2.5 text-xs"
                  >
                    <Activity className="w-3.5 h-3.5" /> Check
                  </button>
                  <button
                    type="button"
                    onClick={() => togglePauseMutation.mutate({ id: t.id, paused: t.is_paused })}
                    className="ops-btn-secondary py-1 px-2.5 text-xs"
                  >
                    {t.is_paused ? <Play className="w-3.5 h-3.5" /> : <Pause className="w-3.5 h-3.5" />}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </ChartCard>
      </div>
    </div>
  );
}
