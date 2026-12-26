import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Cpu, Flame, Play, RefreshCw, ShieldAlert } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type {
  DemoFaultState,
  DemoServicesState,
  DemoTrafficResult,
  InfrastructureHost,
} from "../types/api";
import { StatusBadge } from "./DashboardPage";

export function InfrastructurePage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [faultService, setFaultService] = useState("mock-payment-service");
  const [faultType, setFaultType] = useState("latency");
  const [trafficResult, setTrafficResult] = useState<DemoTrafficResult | null>(null);

  const hostsQuery = useQuery({
    queryKey: ["infrastructure", activeOrg?.id],
    queryFn: () =>
      apiRequest<InfrastructureHost[]>(
        `/organizations/${activeOrg!.id}/observability/infrastructure`
      ),
    enabled: Boolean(activeOrg),
  });

  const demoQuery = useQuery({
    queryKey: ["demo-services", activeOrg?.id],
    queryFn: () =>
      apiRequest<DemoServicesState>(
        `/organizations/${activeOrg!.id}/observability/demo/services`
      ),
    enabled: Boolean(activeOrg),
  });

  const collectHostMutation = useMutation({
    mutationFn: () =>
      apiRequest<InfrastructureHost>(
        `/organizations/${activeOrg!.id}/observability/infrastructure/collect`,
        { method: "POST" }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["infrastructure", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["metrics", activeOrg?.id] });
    },
  });

  const injectFaultMutation = useMutation({
    mutationFn: () =>
      apiRequest<DemoFaultState>(
        `/organizations/${activeOrg!.id}/observability/demo/faults`,
        {
          method: "POST",
          body: JSON.stringify({
            service_name: faultService,
            fault_type: faultType,
            ttl_seconds: 120,
          }),
        }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["demo-services", activeOrg?.id] });
    },
  });

  const clearFaultMutation = useMutation({
    mutationFn: (svc: string) =>
      apiRequest<void>(
        `/organizations/${activeOrg!.id}/observability/demo/faults/${svc}`,
        { method: "DELETE" }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["demo-services", activeOrg?.id] });
    },
  });

  const trafficMutation = useMutation({
    mutationFn: () =>
      apiRequest<DemoTrafficResult>(
        `/organizations/${activeOrg!.id}/observability/demo/traffic`,
        {
          method: "POST",
          body: JSON.stringify({ requests: 5 }),
        }
      ),
    onSuccess: (res) => {
      setTrafficResult(res);
      void queryClient.invalidateQueries({ queryKey: ["metrics", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["logs", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["traces", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["dependencies", activeOrg?.id] });
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const handleInject = (e: FormEvent) => {
    e.preventDefault();
    injectFaultMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Infrastructure & Demo Mesh</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Collect real local host metrics and run safe, time-bounded fault injection on the 6 demo services.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => collectHostMutation.mutate()}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-sm font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <RefreshCw className="w-4 h-4" /> Collect Host Metrics
          </button>
          <button
            type="button"
            onClick={() => trafficMutation.mutate()}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
          >
            <Play className="w-4 h-4" /> Generate Demo Traffic
          </button>
        </div>
      </div>

      {trafficResult && (
        <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-sm">
          Executed {trafficResult.requests_executed} checkout flows across 6 demo services •{" "}
          {trafficResult.metrics_recorded} metrics • {trafficResult.logs_recorded} logs •{" "}
          {trafficResult.errors_observed} errors observed.
        </div>
      )}

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
        <h2 className="text-base font-semibold mb-4 flex items-center gap-2">
          <Cpu className="w-4 h-4 text-indigo-500" />
          Host Resource Utilization
        </h2>
        {(hostsQuery.data ?? []).length === 0 ? (
          <p className="text-sm text-slate-500">Click "Collect Host Metrics" to snapshot CPU, Memory, and Disk.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {(hostsQuery.data ?? []).map((h) => (
              <div key={h.id} className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-semibold">{h.hostname}</span>
                  <StatusBadge status={h.status} />
                </div>
                <div className="text-xs text-slate-500">
                  CPU: {h.cpu_percent}% • Memory: {h.memory_percent}% • Disk: {h.disk_percent}%
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-4">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <Flame className="w-4 h-4 text-amber-500" />
          Controlled Fault Injection (Local Demo Services Only)
        </h2>
        <form onSubmit={handleInject} className="flex flex-wrap gap-3">
          <select
            value={faultService}
            onChange={(e) => setFaultService(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            {(demoQuery.data?.demo_services ?? []).map((svc) => (
              <option key={svc} value={svc}>
                {svc}
              </option>
            ))}
          </select>
          <select
            value={faultType}
            onChange={(e) => setFaultType(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            <option value="latency">Increased API Latency</option>
            <option value="http_error">HTTP 500 Errors</option>
            <option value="unavailable">Service Unavailable (503)</option>
            <option value="db_failure">Database Connection Failure</option>
            <option value="dependency_failure">Dependency Failure</option>
          </select>
          <button
            type="submit"
            className="px-4 py-2 rounded-lg bg-amber-600 hover:bg-amber-500 text-white text-sm font-medium"
          >
            Inject Fault (120s TTL)
          </button>
        </form>

        {(demoQuery.data?.active_faults ?? []).length > 0 && (
          <div className="space-y-2 pt-2">
            {(demoQuery.data?.active_faults ?? []).map((f) => (
              <div
                key={f.service_name}
                className="flex items-center justify-between p-3 rounded-lg bg-amber-500/10 border border-amber-500/30 text-sm"
              >
                <div className="flex items-center gap-2">
                  <ShieldAlert className="w-4 h-4 text-amber-500" />
                  <span>
                    <strong>{f.service_name}</strong>: {f.fault_type}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => clearFaultMutation.mutate(f.service_name)}
                  className="text-xs px-2.5 py-1 rounded border border-amber-500/40 hover:bg-amber-500/20"
                >
                  Clear
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
