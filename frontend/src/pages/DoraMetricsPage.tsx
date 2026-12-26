import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { BarChart2 } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { DoraMetrics } from "../types/api";

export function DoraMetricsPage() {
  const { activeOrg } = useAuth();
  const [source, setSource] = useState("");

  const doraQuery = useQuery({
    queryKey: ["dora", activeOrg?.id, source],
    queryFn: () => {
      const qs = source ? `?source=${encodeURIComponent(source)}` : "";
      return apiRequest<DoraMetrics>(
        `/organizations/${activeOrg!.id}/delivery/dora${qs}`
      );
    },
    enabled: Boolean(activeOrg),
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const d = doraQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">DORA Metrics & Release Analytics</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Delivery frequency, lead time, change failure rate, and recovery time by data source.
          </p>
        </div>
        <select
          value={source}
          onChange={(e) => setSource(e.target.value)}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="">All Sources</option>
          <option value="github_event">GitHub Events Only</option>
          <option value="local_simulation">Local Simulation Only</option>
        </select>
      </div>

      {!d ? (
        <p className="text-sm text-slate-500">Loading DORA metrics...</p>
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Tile label="Total Deployments" value={String(d.total_deployments)} />
            <Tile
              label="Deployments / Day"
              value={String(d.deployment_frequency_per_day)}
            />
            <Tile
              label="Change Failure Rate"
              value={`${(d.change_failure_rate * 100).toFixed(1)}%`}
            />
            <Tile
              label="Avg Lead Time"
              value={
                d.avg_change_lead_time_seconds !== null
                  ? `${d.avg_change_lead_time_seconds}s`
                  : "N/A"
              }
            />
          </div>

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-2">
            <h2 className="text-base font-semibold flex items-center gap-2">
              <BarChart2 className="w-4 h-4 text-indigo-500" />
              Deployment Risk Distribution (source: {d.data_source})
            </h2>
            {Object.entries(d.risk_distribution).map(([level, count]) => (
              <div key={level} className="flex justify-between text-sm py-1 border-b border-slate-800/40">
                <span>{level}</span>
                <span className="font-mono">{count}</span>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

function Tile({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
      <div className="text-xs uppercase text-slate-500">{label}</div>
      <div className="text-2xl font-bold mt-1">{value}</div>
    </div>
  );
}
