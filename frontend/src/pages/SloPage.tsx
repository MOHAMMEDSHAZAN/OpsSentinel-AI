import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Gauge, Plus } from "lucide-react";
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
    queryFn: () =>
      apiRequest<SloEvaluation[]>(
        `/organizations/${activeOrg!.id}/enterprise/slos`
      ),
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

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    createMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">SLI, SLO & Error Budget Management</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Real telemetry SLI evaluation, error budget consumption, and burn-rate tracking.
        </p>
      </div>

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
          placeholder="SLO name"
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
          step="0.01"
          min={50}
          max={100}
          value={target}
          onChange={(e) => setTarget(Number(e.target.value))}
          className="w-24 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
        >
          Create SLO
        </button>
      </form>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-3">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <Gauge className="w-4 h-4 text-indigo-500" />
          Service Level Objectives ({(slosQuery.data ?? []).length})
        </h2>
        {(slosQuery.data ?? []).map((s) => (
          <div key={s.slo_id} className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800 text-xs flex justify-between">
            <div>
              <div className="font-semibold text-sm">
                {s.name} ({s.service_name}) — Target {s.target_percentage}%
              </div>
              <div className="text-slate-400">
                SLI: {s.current_sli_percentage !== null ? `${s.current_sli_percentage}%` : "Insufficient Data"} •
                Remaining Budget:{" "}
                {s.remaining_error_budget_percentage !== null
                  ? `${s.remaining_error_budget_percentage}%`
                  : "N/A"}
              </div>
            </div>
            <span className="font-semibold">{s.status}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
