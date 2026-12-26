import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Check, Plus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { AlertRecord, AlertRule } from "../types/api";

export function AlertsPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [serviceName, setServiceName] = useState("order-service");
  const [metricName, setMetricName] = useState("api_latency_ms");
  const [threshold, setThreshold] = useState(400);

  const rulesQuery = useQuery({
    queryKey: ["alert-rules", activeOrg?.id],
    queryFn: () =>
      apiRequest<AlertRule[]>(
        `/organizations/${activeOrg!.id}/reliability/alert-rules`
      ),
    enabled: Boolean(activeOrg),
  });

  const alertsQuery = useQuery({
    queryKey: ["alerts", activeOrg?.id],
    queryFn: () =>
      apiRequest<AlertRecord[]>(
        `/organizations/${activeOrg!.id}/reliability/alerts`
      ),
    enabled: Boolean(activeOrg),
  });

  const createRuleMutation = useMutation({
    mutationFn: () =>
      apiRequest<AlertRule>(
        `/organizations/${activeOrg!.id}/reliability/alert-rules`,
        {
          method: "POST",
          body: JSON.stringify({
            name,
            service_name: serviceName,
            metric_name: metricName,
            threshold,
          }),
        }
      ),
    onSuccess: () => {
      setName("");
      void queryClient.invalidateQueries({ queryKey: ["alert-rules", activeOrg?.id] });
    },
  });

  const ackMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest<AlertRecord>(
        `/organizations/${activeOrg!.id}/reliability/alerts/${id}/acknowledge`,
        { method: "POST" }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["alerts", activeOrg?.id] });
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    createRuleMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Alert Management & Deduplication</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Fingerprinted alerts with occurrence counts, cooldowns, and incident correlation.
        </p>
      </div>

      <form
        onSubmit={handleCreate}
        className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 flex flex-wrap gap-3 items-center"
      >
        <Plus className="w-4 h-4 text-indigo-500" />
        <input
          type="text"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Rule name"
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <input
          type="text"
          required
          value={serviceName}
          onChange={(e) => setServiceName(e.target.value)}
          placeholder="Service"
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <input
          type="text"
          required
          value={metricName}
          onChange={(e) => setMetricName(e.target.value)}
          placeholder="Metric"
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <input
          type="number"
          required
          value={threshold}
          onChange={(e) => setThreshold(Number(e.target.value))}
          className="w-24 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
        >
          Add Rule
        </button>
      </form>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-3">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <Bell className="w-4 h-4 text-indigo-500" />
          Alerts ({(alertsQuery.data ?? []).length}) • Configured Rules ({(rulesQuery.data ?? []).length})
        </h2>
        {(alertsQuery.data ?? []).length === 0 ? (
          <p className="text-sm text-slate-500">No alerts firing.</p>
        ) : (
          (alertsQuery.data ?? []).map((a) => (
            <div
              key={a.id}
              className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-3 text-sm"
            >
              <div>
                <div className="font-medium">
                  [{a.severity}] {a.title}
                </div>
                <div className="text-xs text-slate-500">
                  occurrences: {a.occurrence_count} • status: {a.status}
                </div>
              </div>
              {a.status === "firing" && (
                <button
                  type="button"
                  onClick={() => ackMutation.mutate(a.id)}
                  className="inline-flex items-center gap-1 px-3 py-1 rounded border border-slate-300 dark:border-slate-700 text-xs hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  <Check className="w-3 h-3" /> Acknowledge
                </button>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
