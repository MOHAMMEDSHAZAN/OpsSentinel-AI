import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Pause, Play, Plus, RefreshCw } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiRequest } from "../lib/api";
import type {
  HealthCheckResult,
  MonitoringTarget,
  ServiceItem,
} from "../types/api";
import { StatusBadge } from "./DashboardPage";

export function MonitoringPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [serviceId, setServiceId] = useState("");
  const [name, setName] = useState("");
  const [targetUrl, setTargetUrl] = useState("http://localhost:8000/api/v1/health");
  const [isDemoTarget, setIsDemoTarget] = useState(true);
  const [latencyThreshold, setLatencyThreshold] = useState(500);
  const [error, setError] = useState<string | null>(null);
  const [lastCheck, setLastCheck] = useState<HealthCheckResult | null>(null);

  const servicesQuery = useQuery({
    queryKey: ["services", activeOrg?.id],
    queryFn: () =>
      apiRequest<ServiceItem[]>(`/organizations/${activeOrg!.id}/services`),
    enabled: Boolean(activeOrg),
  });

  const targetsQuery = useQuery({
    queryKey: ["targets", activeOrg?.id],
    queryFn: () =>
      apiRequest<MonitoringTarget[]>(
        `/organizations/${activeOrg!.id}/monitoring-targets`
      ),
    enabled: Boolean(activeOrg),
  });

  const createTargetMutation = useMutation({
    mutationFn: () =>
      apiRequest<MonitoringTarget>(
        `/organizations/${activeOrg!.id}/monitoring-targets`,
        {
          method: "POST",
          body: JSON.stringify({
            service_id: serviceId,
            name,
            target_url: targetUrl,
            is_demo_target: isDemoTarget,
            latency_threshold_ms: latencyThreshold,
          }),
        }
      ),
    onSuccess: () => {
      setName("");
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["targets", activeOrg?.id] });
    },
    onError: (err) => {
      setError(
        err instanceof ApiError ? err.message : "Failed to register target."
      );
    },
  });

  const checkMutation = useMutation({
    mutationFn: (targetId: string) =>
      apiRequest<HealthCheckResult>(
        `/organizations/${activeOrg!.id}/monitoring-targets/${targetId}/check`,
        { method: "POST" }
      ),
    onSuccess: (res) => {
      setLastCheck(res);
      void queryClient.invalidateQueries({ queryKey: ["targets", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["services", activeOrg?.id] });
    },
  });

  const pauseMutation = useMutation({
    mutationFn: (targetId: string) =>
      apiRequest<MonitoringTarget>(
        `/organizations/${activeOrg!.id}/monitoring-targets/${targetId}/pause`,
        { method: "POST" }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["targets", activeOrg?.id] });
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const services = servicesQuery.data ?? [];

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!serviceId && services.length > 0) {
      setError("Please select a service.");
      return;
    }
    createTargetMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Live Infrastructure Monitoring</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          SSRF-validated HTTP health probes for authorized services and local
          demo targets.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-4"
      >
        <h2 className="text-base font-semibold flex items-center gap-2">
          <Plus className="w-4 h-4 text-indigo-500" />
          Register Monitoring Target
        </h2>
        {error && (
          <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-500 text-sm">
            {error}
          </div>
        )}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <select
            required
            value={serviceId}
            onChange={(e) => setServiceId(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            <option value="">Select service...</option>
            {services.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} ({s.environment})
              </option>
            ))}
          </select>
          <input
            type="text"
            required
            minLength={2}
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Target name (e.g. Health Probe)"
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <input
            type="url"
            required
            value={targetUrl}
            onChange={(e) => setTargetUrl(e.target.value)}
            placeholder="https://example.com/health"
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <input
            type="number"
            min={10}
            max={60000}
            value={latencyThreshold}
            onChange={(e) => setLatencyThreshold(Number(e.target.value))}
            placeholder="Threshold (ms)"
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <label className="inline-flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={isDemoTarget}
              onChange={(e) => setIsDemoTarget(e.target.checked)}
              className="rounded"
            />
            Local Demo Target (allows approved demo hostnames such as
            localhost)
          </label>
          <button
            type="submit"
            disabled={createTargetMutation.isPending}
            className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium disabled:opacity-50"
          >
            {createTargetMutation.isPending ? "Registering..." : "Add Target"}
          </button>
        </div>
      </form>

      {lastCheck && (
        <div className="p-4 rounded-xl bg-indigo-500/10 border border-indigo-500/30 text-sm flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Activity className="w-4 h-4 text-indigo-400" />
            <span>
              Latest Check: <StatusBadge status={lastCheck.status} /> • HTTP{" "}
              {lastCheck.status_code ?? "N/A"} •{" "}
              {lastCheck.latency_ms ?? "-"} ms
            </span>
          </div>
          {lastCheck.error_message && (
            <span className="text-xs text-red-400">{lastCheck.error_message}</span>
          )}
        </div>
      )}

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
        <h2 className="text-base font-semibold mb-4">Configured Probes</h2>
        {(targetsQuery.data ?? []).length === 0 ? (
          <p className="text-sm text-slate-500 dark:text-slate-400">
            No monitoring targets configured yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="border-b border-slate-200 dark:border-slate-800 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2.5 pr-4">Target</th>
                  <th className="py-2.5 pr-4">URL</th>
                  <th className="py-2.5 pr-4">Scope</th>
                  <th className="py-2.5 pr-4">Status</th>
                  <th className="py-2.5 pr-4">Latency</th>
                  <th className="py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {(targetsQuery.data ?? []).map((t) => (
                  <tr key={t.id}>
                    <td className="py-3 pr-4 font-medium">{t.name}</td>
                    <td className="py-3 pr-4 font-mono text-xs">{t.target_url}</td>
                    <td className="py-3 pr-4">
                      {t.is_demo_target ? "Demo" : "External"}
                    </td>
                    <td className="py-3 pr-4">
                      <StatusBadge status={t.last_status} />
                    </td>
                    <td className="py-3 pr-4">
                      {t.last_latency_ms !== null ? `${t.last_latency_ms} ms` : "-"}
                    </td>
                    <td className="py-3 text-right space-x-2">
                      <button
                        type="button"
                        onClick={() => checkMutation.mutate(t.id)}
                        disabled={checkMutation.isPending}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-indigo-600 hover:bg-indigo-500 text-white text-xs"
                      >
                        <RefreshCw className="w-3 h-3" /> Check Now
                      </button>
                      <button
                        type="button"
                        onClick={() => pauseMutation.mutate(t.id)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-300 dark:border-slate-700 text-xs"
                      >
                        {t.is_paused ? (
                          <>
                            <Play className="w-3 h-3" /> Resume
                          </>
                        ) : (
                          <>
                            <Pause className="w-3 h-3" /> Pause
                          </>
                        )}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
