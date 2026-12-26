import { FormEvent, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Cloud, DollarSign, Plus, TrendingUp } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChartCard, MetricCard, OrgRequiredBanner, PageHeader, StatusPill } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { CloudResource, CostForecast, CostRecommendation } from "../types/api";

export function FinOpsPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [serviceName, setServiceName] = useState("order-service");
  const [costDollars, setCostDollars] = useState("100");
  const [cpuUtil, setCpuUtil] = useState(10);

  const resourcesQuery = useQuery({
    queryKey: ["finops-resources", activeOrg?.id],
    queryFn: () => apiRequest<CloudResource[]>(`/organizations/${activeOrg!.id}/enterprise/finops/resources`),
    enabled: Boolean(activeOrg),
  });

  const recsQuery = useQuery({
    queryKey: ["finops-recs", activeOrg?.id],
    queryFn: () => apiRequest<CostRecommendation[]>(`/organizations/${activeOrg!.id}/enterprise/finops/recommendations`),
    enabled: Boolean(activeOrg),
  });

  const forecastQuery = useQuery({
    queryKey: ["finops-forecast", activeOrg?.id],
    queryFn: () => apiRequest<CostForecast>(`/organizations/${activeOrg!.id}/enterprise/finops/forecast`),
    enabled: Boolean(activeOrg),
  });

  const addMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/organizations/${activeOrg!.id}/enterprise/finops/resources`, {
        method: "POST",
        body: JSON.stringify({
          resource_name: name,
          category: "compute",
          provider: "local_demo",
          service_name: serviceName,
          allocated_cpu: 4,
          allocated_memory_gb: 8,
          avg_cpu_utilization: cpuUtil,
          monthly_cost_cents: Math.round(Number(costDollars || "0") * 100),
          is_simulated: true,
        }),
      }),
    onSuccess: () => {
      setName("");
      void queryClient.invalidateQueries({ queryKey: ["finops-resources", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["finops-recs", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["finops-forecast", activeOrg?.id] });
    },
  });

  const resources = resourcesQuery.data ?? [];
  const recs = recsQuery.data ?? [];
  const forecast = forecastQuery.data;

  const totalCost = resources.reduce((acc, r) => acc + r.monthly_cost_cents / 100, 0);
  const potentialSavings = recs.reduce((acc, r) => acc + r.estimated_monthly_savings_cents / 100, 0);

  const chartData = useMemo(
    () =>
      resources.map((r) => ({
        name: r.name,
        cost: Number((r.monthly_cost_cents / 100).toFixed(2)),
        cpu: Number(r.avg_cpu_utilization.toFixed(1)),
      })),
    [resources]
  );

  if (!activeOrg) return <OrgRequiredBanner />;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    addMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Cloud FinOps & Cost Optimization"
        subtitle="Exact-cent billing inventory, utilization-based rightsizing recommendations, and chronological cost forecasts"
        badge={<StatusPill label="estimated / simulated" tone="warning" />}
      />

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetricCard
          label="Monthly Recorded / Estimated Spend"
          value={`$${totalCost.toFixed(2)}`}
          subtext={`${resources.length} inventoried resources`}
          icon={<DollarSign className="h-4 w-4" />}
          tone="accent"
          simulated
        />
        <MetricCard
          label="Potential Rightsizing Savings"
          value={`$${potentialSavings.toFixed(2)}`}
          subtext={`${recs.length} non-destructive recommendations`}
          icon={<Cloud className="h-4 w-4" />}
          tone="success"
          simulated
        />
        <MetricCard
          label="Projected Next Month"
          value={
            forecast?.next_period_forecast_usd != null
              ? `$${forecast.next_period_forecast_usd.toFixed(2)}`
              : "Insufficient Data"
          }
          subtext={forecast ? `Status: ${forecast.status} (${forecast.periods_observed} periods)` : "Need billing history"}
          icon={<TrendingUp className="h-4 w-4" />}
          tone="info"
          simulated
        />
      </div>

      <form onSubmit={handleSubmit} className="ops-card p-4 flex flex-wrap gap-3 items-center">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Resource name (e.g. order-worker-01)"
          required
          className="ops-input flex-1 min-w-[200px]"
        />
        <input
          value={serviceName}
          onChange={(e) => setServiceName(e.target.value)}
          placeholder="Service"
          className="ops-input w-40"
        />
        <input
          type="number"
          value={costDollars}
          onChange={(e) => setCostDollars(e.target.value)}
          placeholder="Monthly USD"
          aria-label="Monthly USD"
          className="ops-input w-32"
        />
        <input
          type="number"
          value={cpuUtil}
          onChange={(e) => setCpuUtil(Number(e.target.value))}
          placeholder="CPU %"
          aria-label="CPU utilization percent"
          className="ops-input w-24"
        />
        <button type="submit" className="ops-btn-primary text-xs">
          <Plus className="w-3.5 h-3.5" /> Add Cloud Resource
        </button>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard title="Cost Breakdown by Resource (USD)" subtitle="Simulated / imported resource costs">
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#263449" />
                <XAxis dataKey="name" tick={{ fontSize: 10, fill: "#94A3B8" }} />
                <YAxis tick={{ fontSize: 10, fill: "#94A3B8" }} />
                <Tooltip contentStyle={{ backgroundColor: "#111C2E", borderColor: "#263449", fontSize: 12 }} />
                <Bar dataKey="cost" name="Monthly Cost ($)" fill="#38BDF8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard title="Rightsizing Recommendations" subtitle="Advisory only — never auto-terminates">
          <div className="space-y-2.5 max-h-56 overflow-y-auto">
            {recs.map((rec, i) => (
              <div key={i} className="ops-elevated p-3 text-xs space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-semibold">{rec.resource_name}</span>
                  <span className="font-mono text-[#34D399]">
                    Save ${(rec.estimated_monthly_savings_cents / 100).toFixed(2)}/mo
                  </span>
                </div>
                <p className="text-[#94A3B8]">{rec.proposed_configuration} ({rec.methodology})</p>
              </div>
            ))}
            {recs.length === 0 && (
              <p className="text-xs text-[#94A3B8] py-8 text-center">
                No underutilized resources flagged.
              </p>
            )}
          </div>
        </ChartCard>
      </div>
    </div>
  );
}
