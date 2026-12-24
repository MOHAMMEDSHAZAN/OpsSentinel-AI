import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Cloud, DollarSign, Plus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type {
  CloudResource,
  CostForecast,
  CostRecommendation,
} from "../types/api";

export function FinOpsPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [serviceName, setServiceName] = useState("order-service");
  const [costDollars, setCostDollars] = useState("100");
  const [cpuUtil, setCpuUtil] = useState(10);

  const resourcesQuery = useQuery({
    queryKey: ["finops-resources", activeOrg?.id],
    queryFn: () =>
      apiRequest<CloudResource[]>(
        `/organizations/${activeOrg!.id}/enterprise/finops/resources`
      ),
    enabled: Boolean(activeOrg),
  });

  const recsQuery = useQuery({
    queryKey: ["finops-recs", activeOrg?.id],
    queryFn: () =>
      apiRequest<CostRecommendation[]>(
        `/organizations/${activeOrg!.id}/enterprise/finops/recommendations`
      ),
    enabled: Boolean(activeOrg),
  });

  const forecastQuery = useQuery({
    queryKey: ["finops-forecast", activeOrg?.id],
    queryFn: () =>
      apiRequest<CostForecast>(
        `/organizations/${activeOrg!.id}/enterprise/finops/forecast`
      ),
    enabled: Boolean(activeOrg),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest<CloudResource>(
        `/organizations/${activeOrg!.id}/enterprise/finops/resources`,
        {
          method: "POST",
          body: JSON.stringify({
            name,
            service_name: serviceName,
            avg_cpu_utilization: cpuUtil,
            avg_memory_utilization: 15,
            monthly_cost_cents: Math.round(Number(costDollars) * 100),
            cost_source: "simulated",
          }),
        }
      ),
    onSuccess: () => {
      setName("");
      void queryClient.invalidateQueries({ queryKey: ["finops-resources", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["finops-recs", activeOrg?.id] });
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const forecast = forecastQuery.data;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    createMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">FinOps & Cloud Cost Optimization</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Cloud resource inventory, exact-cent billing, rightsizing recommendations, and cost forecasting.
        </p>
      </div>

      {forecast && (
        <div className="p-4 rounded-xl bg-indigo-500/10 border border-indigo-500/30 text-sm flex items-center gap-2">
          <DollarSign className="w-4 h-4 text-indigo-400" />
          <span>
            Next-Period Forecast (Estimate):{" "}
            <strong>${forecast.next_period_forecast_usd.toFixed(2)}</strong> • Periods:{" "}
            {forecast.periods_observed}
            {forecast.mae_usd !== null ? ` • Holdout MAE: $${forecast.mae_usd}` : ""}
          </span>
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 flex flex-wrap gap-3 items-center"
      >
        <Plus className="w-4 h-4 text-indigo-500" />
        <input
          type="text"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Resource name"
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
          type="number"
          value={costDollars}
          onChange={(e) => setCostDollars(e.target.value)}
          placeholder="Monthly USD"
          className="w-28 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <input
          type="number"
          min={0}
          max={100}
          value={cpuUtil}
          onChange={(e) => setCpuUtil(Number(e.target.value))}
          placeholder="CPU %"
          className="w-24 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
        >
          Add Resource
        </button>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-2.5">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Cloud className="w-4 h-4 text-indigo-500" />
            Resources ({(resourcesQuery.data ?? []).length})
          </h2>
          {(resourcesQuery.data ?? []).map((r) => (
            <div key={r.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 text-xs">
              <div className="font-semibold">
                {r.name} ({r.service_name}) — ${(r.monthly_cost_cents / 100).toFixed(2)}/mo [{r.cost_source}]
              </div>
              <div className="text-slate-400">
                CPU: {r.avg_cpu_utilization}% • Mem: {r.avg_memory_utilization}%
              </div>
            </div>
          ))}
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-2.5">
          <h2 className="text-base font-semibold">Rightsizing Recommendations</h2>
          {(recsQuery.data ?? []).length === 0 ? (
            <p className="text-sm text-slate-500">No underutilized resources detected.</p>
          ) : (
            (recsQuery.data ?? []).map((rec) => (
              <div key={rec.resource_id} className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-xs">
                <div className="font-semibold">
                  {rec.resource_name} → {rec.proposed_configuration}
                </div>
                <div>
                  Est. Savings: ${(rec.estimated_monthly_savings_cents / 100).toFixed(2)}/mo •{" "}
                  {rec.methodology}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
