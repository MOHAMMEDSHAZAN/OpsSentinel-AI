import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Plus, Rocket, ShieldCheck, Split } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiRequest } from "../lib/api";
import type {
  CanaryExperiment,
  DeploymentItem,
  DeploymentRiskAssessment,
} from "../types/api";

export function DeploymentsPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [serviceName, setServiceName] = useState("order-service");
  const [commitSha, setCommitSha] = useState("abc1234def");
  const [version, setVersion] = useState("v1.2.0");
  const [environment, setEnvironment] = useState("staging");
  const [hasDbMigration, setHasDbMigration] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const depsQuery = useQuery({
    queryKey: ["deployments", activeOrg?.id],
    queryFn: () =>
      apiRequest<DeploymentItem[]>(
        `/organizations/${activeOrg!.id}/delivery/deployments`
      ),
    enabled: Boolean(activeOrg),
  });

  const riskQuery = useQuery({
    queryKey: ["dep-risk", activeOrg?.id, selectedId],
    queryFn: () =>
      apiRequest<DeploymentRiskAssessment[]>(
        `/organizations/${activeOrg!.id}/delivery/deployments/${selectedId}/risk`
      ),
    enabled: Boolean(activeOrg && selectedId),
  });

  const canaryQuery = useQuery({
    queryKey: ["dep-canary", activeOrg?.id, selectedId],
    queryFn: () =>
      apiRequest<CanaryExperiment[]>(
        `/organizations/${activeOrg!.id}/delivery/deployments/${selectedId}/canary`
      ),
    enabled: Boolean(activeOrg && selectedId),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest<DeploymentItem>(
        `/organizations/${activeOrg!.id}/delivery/deployments`,
        {
          method: "POST",
          body: JSON.stringify({
            service_name: serviceName,
            commit_sha: commitSha,
            release_version: version,
            environment,
            has_db_migration: hasDbMigration,
          }),
        }
      ),
    onSuccess: (d) => {
      setSelectedId(d.id);
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["deployments", activeOrg?.id] });
    },
  });

  const validateMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/organizations/${activeOrg!.id}/delivery/deployments/${id}/validate`, {
        method: "POST",
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["deployments", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["dep-risk", activeOrg?.id, selectedId] });
    },
  });

  const approveMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/organizations/${activeOrg!.id}/delivery/deployments/${id}/approve`, {
        method: "POST",
        body: JSON.stringify({ decision: "approved", comment: "Approved via UI" }),
      }),
    onSuccess: () => {
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["deployments", activeOrg?.id] });
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Approval failed.");
    },
  });

  const canaryMutation = useMutation({
    mutationFn: ({ id, errRate }: { id: string; errRate: number }) =>
      apiRequest(`/organizations/${activeOrg!.id}/delivery/deployments/${id}/canary`, {
        method: "POST",
        body: JSON.stringify({
          candidate_error_rate: errRate,
          candidate_latency_ms: errRate > 0.05 ? 550 : 42,
        }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["deployments", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["dep-canary", activeOrg?.id, selectedId] });
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const deployments = depsQuery.data ?? [];
  const selected = deployments.find((d) => d.id === selectedId) ?? deployments[0] ?? null;
  const latestRisk = (riskQuery.data ?? [])[0] ?? null;
  const latestCanary = (canaryQuery.data ?? [])[0] ?? null;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    createMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Deployment Safety, Risk & Canary Rollout</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Pre-deployment validation, explainable 0–100 risk scoring, approval queue, and local canary simulation.
        </p>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-500 text-sm">
          {error}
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
          value={serviceName}
          onChange={(e) => setServiceName(e.target.value)}
          placeholder="Service"
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <input
          type="text"
          required
          minLength={7}
          value={commitSha}
          onChange={(e) => setCommitSha(e.target.value)}
          placeholder="Commit SHA"
          className="w-32 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <input
          type="text"
          required
          value={version}
          onChange={(e) => setVersion(e.target.value)}
          placeholder="Version"
          className="w-24 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <select
          value={environment}
          onChange={(e) => setEnvironment(e.target.value)}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="development">development</option>
          <option value="staging">staging</option>
          <option value="production">production</option>
        </select>
        <label className="inline-flex items-center gap-1.5 text-xs">
          <input
            type="checkbox"
            checked={hasDbMigration}
            onChange={(e) => setHasDbMigration(e.target.checked)}
          />
          DB Migration
        </label>
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
        >
          Create Deployment
        </button>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-2.5">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Rocket className="w-4 h-4 text-indigo-500" />
            Deployments ({deployments.length})
          </h2>
          {deployments.map((d) => (
            <button
              key={d.id}
              type="button"
              onClick={() => setSelectedId(d.id)}
              className={`w-full text-left p-3 rounded-lg border text-xs ${
                selected?.id === d.id
                  ? "border-indigo-500 bg-indigo-500/10"
                  : "border-slate-200 dark:border-slate-800"
              }`}
            >
              <div className="font-semibold flex justify-between">
                <span>
                  {d.service_name} {d.release_version}
                </span>
                <span>{d.status}</span>
              </div>
              <div className="text-slate-400 mt-1">
                {d.environment} • risk: {d.risk_level ?? "unassessed"} ({d.risk_score ?? "-"})
              </div>
            </button>
          ))}
        </div>

        <div className="lg:col-span-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-4">
          {!selected ? (
            <p className="text-sm text-slate-500">Select a deployment to manage validation, approval, and canary rollout.</p>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-lg font-bold">
                    {selected.service_name} {selected.release_version} ({selected.environment})
                  </h2>
                  <p className="text-xs text-slate-500">
                    Status: <strong>{selected.status}</strong> • Source: {selected.source}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => validateMutation.mutate(selected.id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs"
                  >
                    <ShieldCheck className="w-3.5 h-3.5" /> Validate & Score Risk
                  </button>
                  <button
                    type="button"
                    onClick={() => approveMutation.mutate(selected.id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => canaryMutation.mutate({ id: selected.id, errRate: 0.005 })}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 text-xs"
                  >
                    <Split className="w-3.5 h-3.5" /> Canary Step (Healthy)
                  </button>
                  <button
                    type="button"
                    onClick={() => canaryMutation.mutate({ id: selected.id, errRate: 0.25 })}
                    className="px-3 py-1.5 rounded-lg border border-amber-500/40 text-amber-400 text-xs"
                  >
                    Simulate Degraded Canary
                  </button>
                </div>
              </div>

              {latestRisk && (
                <div className="p-4 rounded-xl bg-slate-100 dark:bg-slate-950/60 text-xs space-y-2">
                  <div className="font-semibold">
                    Risk Score: {latestRisk.overall_score}/100 ({latestRisk.risk_level}) —{" "}
                    {latestRisk.recommended_action}
                  </div>
                  <div>Missing Signals: {latestRisk.missing_signals_json}</div>
                </div>
              )}

              {latestCanary && (
                <div className="p-4 rounded-xl bg-indigo-500/10 border border-indigo-500/30 text-xs space-y-1">
                  <div className="font-semibold">
                    Canary Rollout (Local Demo): {latestCanary.current_traffic_percent}% •{" "}
                    {latestCanary.status}
                    {latestCanary.rollback_recommended && " • ROLLBACK RECOMMENDED"}
                  </div>
                  <div>{latestCanary.reason}</div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
