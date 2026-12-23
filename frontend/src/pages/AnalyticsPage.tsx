import { useQuery } from "@tanstack/react-query";
import { Gauge } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { ReliabilityAnalytics } from "../types/api";

export function AnalyticsPage() {
  const { activeOrg } = useAuth();

  const analyticsQuery = useQuery({
    queryKey: ["analytics", activeOrg?.id],
    queryFn: () =>
      apiRequest<ReliabilityAnalytics>(
        `/organizations/${activeOrg!.id}/reliability/analytics`
      ),
    enabled: Boolean(activeOrg),
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const data = analyticsQuery.data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Incident Performance Analytics</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Real MTTD, MTTA, MTTR, alert deduplication, and severity breakdown derived from stored records.
        </p>
      </div>

      {!data ? (
        <p className="text-sm text-slate-500">Loading analytics...</p>
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <MetricTile label="Total Incidents" value={String(data.total_incidents)} />
            <MetricTile
              label="MTTD (seconds)"
              value={data.mttd_seconds !== null ? `${data.mttd_seconds}s` : "N/A"}
            />
            <MetricTile
              label="MTTA (seconds)"
              value={data.mtta_seconds !== null ? `${data.mtta_seconds}s` : "N/A"}
            />
            <MetricTile
              label="MTTR (seconds)"
              value={data.mttr_seconds !== null ? `${data.mttr_seconds}s` : "N/A"}
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-2">
              <h2 className="text-base font-semibold flex items-center gap-2">
                <Gauge className="w-4 h-4 text-indigo-500" />
                Severity Distribution
              </h2>
              {Object.entries(data.severity_distribution).map(([sev, count]) => (
                <div key={sev} className="flex justify-between text-sm py-1 border-b border-slate-800/40">
                  <span>{sev}</span>
                  <span className="font-mono">{count}</span>
                </div>
              ))}
            </div>

            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-2">
              <h2 className="text-base font-semibold">Alert Deduplication</h2>
              <div className="text-sm">Unique Alerts: {data.total_alerts}</div>
              <div className="text-sm">Total Occurrences: {data.total_alert_occurrences}</div>
              <div className="text-sm font-semibold text-emerald-400">
                Deduplication Rate: {(data.alert_deduplication_rate * 100).toFixed(1)}%
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function MetricTile({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
      <div className="text-xs uppercase text-slate-500">{label}</div>
      <div className="text-2xl font-bold mt-1">{value}</div>
    </div>
  );
}
