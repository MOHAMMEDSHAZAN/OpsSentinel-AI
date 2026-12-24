import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Gauge, Plus } from "lucide-react";
import { ChartCard, MetricCard, OrgRequiredBanner, PageHeader, StatusPill } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { SloEvaluation } from "../types/api";

export function SloPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [serviceName, setServiceName] = useState("mock-payment-service");
  const [target, setTarget] = useState(99.9);

  const slosQuery = useQuery({
    queryKey: ["slos", activeOrg?.id],
    queryFn: () => apiRequest<SloEvaluation[]>(`/organizations/${activeOrg!.id}/enterprise/slos`),
    enabled: Boolean(activeOrg),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/organizations/${activeOrg!.id}/enterprise/slos`, {
        method: "POST",
        body: JSON.stringify({
          name,
          service_name: serviceName,
          sli_type: "availability",
          target_percentage: target,
        }),
      }),
    onSuccess: () => {
      setName("");
      void queryClient.invalidateQueries({ queryKey: ["slos", activeOrg?.id] });
    },
  });

  if (!activeOrg) return <OrgRequiredBanner />;

  const slos = slosQuery.data ?? [];
  const compliantCount = slos.filter((s) => s.status === "compliant").length;
  const violatedCount = slos.filter((s) => s.status === "violated").length;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    createMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="SLO & Error Budget Management"
        subtitle="Real telemetry SLI measurement, error budget burn rates, and missing-telemetry protection (Insufficient Data)"
      />

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetricCard label="Configured SLOs" value={slos.length} icon={<Gauge className="h-4 w-4" />} tone="accent" />
        <MetricCard label="Compliant" value={compliantCount} icon={<Gauge className="h-4 w-4" />} tone="success" />
        <MetricCard label="Budget Violated" value={violatedCount} icon={<Gauge className="h-4 w-4" />} tone={violatedCount > 0 ? "critical" : "success"} />
      </div>

      <form onSubmit={handleSubmit} className="ops-card p-4 flex flex-wrap gap-3 items-center">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="SLO name (e.g. Payment Availability)"
          required
          className="ops-input flex-1 min-w-[200px]"
        />
        <input
          value={serviceName}
          onChange={(e) => setServiceName(e.target.value)}
          placeholder="Service"
          className="ops-input w-48"
        />
        <input
          type="number"
          step="0.01"
          min="90"
          max="99.999"
          value={target}
          onChange={(e) => setTarget(Number(e.target.value))}
          aria-label="Target percentage"
          className="ops-input w-28"
        />
        <button type="submit" className="ops-btn-primary text-xs">
          <Plus className="w-3.5 h-3.5" /> Create SLO
        </button>
      </form>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {slos.map((s) => {
          const remaining = s.remaining_error_budget_percentage ?? 0;
          const isInsufficient = s.status === "insufficient_data" || s.current_sli_percentage == null;
          return (
            <ChartCard
              key={s.slo_id}
              title={s.name}
              subtitle={`Service: ${s.service_name} • Target: ${s.target_percentage}%`}
              right={<StatusPill label={isInsufficient ? "Insufficient Data" : s.status} />}
            >
              <div className="space-y-3 text-xs">
                <div className="flex justify-between tabular-nums">
                  <span className="text-[#94A3B8]">Measured SLI</span>
                  <span className="font-mono font-semibold">
                    {s.current_sli_percentage != null ? `${s.current_sli_percentage.toFixed(3)}%` : "Insufficient Data"}
                  </span>
                </div>
                <div>
                  <div className="flex justify-between mb-1 tabular-nums">
                    <span className="text-[#94A3B8]">Remaining Error Budget</span>
                    <span className="font-mono">{remaining.toFixed(1)}%</span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-[#0B1120] overflow-hidden">
                    <div
                      className={`h-full rounded-full ${
                        remaining < 20 ? "bg-[#F87171]" : remaining < 50 ? "bg-[#FBBF24]" : "bg-[#34D399]"
                      }`}
                      style={{ width: `${Math.max(0, Math.min(100, remaining))}%` }}
                    />
                  </div>
                </div>
              </div>
            </ChartCard>
          );
        })}
        {slos.length === 0 && (
          <div className="md:col-span-2 ops-card p-8 text-center text-xs text-[#94A3B8]">
            No SLO objectives configured yet.
          </div>
        )}
      </div>
    </div>
  );
}
