import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { BarChart3 } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { MetricPoint } from "../types/api";

export function MetricsPage() {
  const { activeOrg } = useAuth();
  const [serviceFilter, setServiceFilter] = useState("");
  const [metricFilter, setMetricFilter] = useState("");

  const metricsQuery = useQuery({
    queryKey: ["metrics", activeOrg?.id, serviceFilter, metricFilter],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "120" });
      if (serviceFilter.trim()) params.set("service_name", serviceFilter.trim());
      if (metricFilter.trim()) params.set("metric_name", metricFilter.trim());
      return apiRequest<MetricPoint[]>(
        `/organizations/${activeOrg!.id}/observability/metrics?${params.toString()}`
      );
    },
    enabled: Boolean(activeOrg),
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const points = metricsQuery.data ?? [];
  const maxVal = Math.max(1, ...points.slice(0, 24).map((p) => p.value));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Metrics Explorer</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Historical telemetry ingested from host probes and demo microservices.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 flex flex-wrap gap-3">
        <input
          type="text"
          value={serviceFilter}
          onChange={(e) => setServiceFilter(e.target.value)}
          placeholder="Filter by service (e.g. order-service)"
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm min-w-[220px]"
        />
        <select
          value={metricFilter}
          onChange={(e) => setMetricFilter(e.target.value)}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="">All Metrics</option>
          <option value="api_latency_ms">api_latency_ms</option>
          <option value="http_error_rate">http_error_rate</option>
          <option value="availability">availability</option>
          <option value="cpu_percent">cpu_percent</option>
          <option value="memory_percent">memory_percent</option>
          <option value="disk_percent">disk_percent</option>
          <option value="db_connected">db_connected</option>
        </select>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
        <h2 className="text-base font-semibold mb-4 flex items-center gap-2">
          <BarChart3 className="w-4 h-4 text-indigo-500" />
          Recent Metric Distribution (Latest 24 Samples)
        </h2>
        {points.length === 0 ? (
          <p className="text-sm text-slate-500 dark:text-slate-400">
            No metrics recorded yet. Visit Infrastructure & Demo to collect host metrics or generate traffic.
          </p>
        ) : (
          <div className="h-44 flex items-end gap-1.5 pt-4 border-b border-slate-200 dark:border-slate-800">
            {points
              .slice(0, 24)
              .reverse()
              .map((pt) => {
                const heightPct = Math.max(6, Math.round((pt.value / maxVal) * 100));
                return (
                  <div
                    key={pt.id}
                    className="flex-1 flex flex-col items-center justify-end h-full group relative"
                    title={`${pt.service_name} • ${pt.metric_name}: ${pt.value} ${pt.unit}`}
                  >
                    <div
                      className="w-full rounded-t bg-indigo-500/80 hover:bg-indigo-400 transition-all"
                      style={{ height: `${heightPct}%` }}
                    />
                  </div>
                );
              })}
          </div>
        )}
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="border-b border-slate-200 dark:border-slate-800 text-xs uppercase text-slate-500">
              <tr>
                <th className="py-2.5 pr-4">Timestamp</th>
                <th className="py-2.5 pr-4">Service</th>
                <th className="py-2.5 pr-4">Metric</th>
                <th className="py-2.5">Value</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {points.slice(0, 40).map((pt) => (
                <tr key={pt.id}>
                  <td className="py-2.5 pr-4 text-xs text-slate-500">
                    {new Date(pt.recorded_at).toLocaleString()}
                  </td>
                  <td className="py-2.5 pr-4 font-medium">{pt.service_name}</td>
                  <td className="py-2.5 pr-4 font-mono text-xs">{pt.metric_name}</td>
                  <td className="py-2.5">
                    {pt.value} {pt.unit}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
