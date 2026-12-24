import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { OctagonAlert, Play, ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiRequest } from "../lib/api";
import type {
  RecoveryAnalytics,
  RemediationRequest,
  SafetyStatus,
} from "../types/api";

export function RemediationPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);

  const requestsQuery = useQuery({
    queryKey: ["remediation-requests", activeOrg?.id],
    queryFn: () =>
      apiRequest<RemediationRequest[]>(
        `/organizations/${activeOrg!.id}/remediation/requests`
      ),
    enabled: Boolean(activeOrg),
  });

  const safetyQuery = useQuery({
    queryKey: ["safety-status", activeOrg?.id],
    queryFn: () =>
      apiRequest<SafetyStatus>(
        `/organizations/${activeOrg!.id}/remediation/safety-status`
      ),
    enabled: Boolean(activeOrg),
  });

  const analyticsQuery = useQuery({
    queryKey: ["remediation-analytics", activeOrg?.id],
    queryFn: () =>
      apiRequest<RecoveryAnalytics>(
        `/organizations/${activeOrg!.id}/remediation/analytics`
      ),
    enabled: Boolean(activeOrg),
  });

  const estopMutation = useMutation({
    mutationFn: (active: boolean) =>
      apiRequest(`/organizations/${activeOrg!.id}/remediation/emergency-stop`, {
        method: "POST",
        body: JSON.stringify({
          is_active: active,
          reason: active ? "Manual operator emergency stop" : "Cleared by operator",
        }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["safety-status", activeOrg?.id] });
    },
  });

  const actionMutation = useMutation({
    mutationFn: ({ id, op }: { id: string; op: "dry-run" | "approve" | "execute" }) =>
      apiRequest(`/organizations/${activeOrg!.id}/remediation/requests/${id}/${op}`, {
        method: "POST",
        body: op === "approve" ? JSON.stringify({ decision: "approved" }) : undefined,
      }),
    onSuccess: () => {
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["remediation-requests", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["remediation-analytics", activeOrg?.id] });
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Remediation action failed.");
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const safety = safetyQuery.data;
  const analytics = analyticsQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Safe Remediation & Self-Healing</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Dry-run planning, human approvals, scoped local demo execution, and circuit breakers.
          </p>
        </div>
        <button
          type="button"
          onClick={() => estopMutation.mutate(!(safety?.emergency_stop_active ?? false))}
          className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium text-white ${
            safety?.emergency_stop_active
              ? "bg-emerald-600 hover:bg-emerald-500"
              : "bg-red-600 hover:bg-red-500"
          }`}
        >
          <OctagonAlert className="w-4 h-4" />
          {safety?.emergency_stop_active ? "Clear Emergency Stop" : "Activate Emergency Stop"}
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 text-sm">
          {error}
        </div>
      )}

      {analytics && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <Stat label="Total Requests" value={String(analytics.total_requests)} />
          <Stat label="Approved" value={String(analytics.approved_requests)} />
          <Stat label="Succeeded" value={String(analytics.succeeded_requests)} />
          <Stat
            label="Success Rate"
            value={`${(analytics.recovery_success_rate * 100).toFixed(1)}%`}
          />
        </div>
      )}

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-3">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-indigo-500" />
          Remediation Requests ({(requestsQuery.data ?? []).length})
        </h2>
        {(requestsQuery.data ?? []).length === 0 ? (
          <p className="text-sm text-slate-500">No remediation requests created yet.</p>
        ) : (
          (requestsQuery.data ?? []).map((r) => (
            <div
              key={r.id}
              className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 flex flex-wrap justify-between gap-3 text-xs"
            >
              <div>
                <div className="font-semibold text-sm">
                  {r.action_id} → {r.target_service} ({r.target_environment} • {r.mode})
                </div>
                <div className="text-slate-400 mt-1">
                  Status: <strong>{r.status}</strong>
                  {r.verification_outcome ? ` • Verification: ${r.verification_outcome}` : ""}
                </div>
              </div>
              <div className="flex flex-wrap gap-2 items-center">
                {r.status === "Draft" && (
                  <button
                    type="button"
                    onClick={() => actionMutation.mutate({ id: r.id, op: "dry-run" })}
                    className="px-3 py-1 rounded border border-slate-300 dark:border-slate-700"
                  >
                    Dry-Run
                  </button>
                )}
                {r.status === "Dry Run Completed" && (
                  <button
                    type="button"
                    onClick={() => actionMutation.mutate({ id: r.id, op: "approve" })}
                    className="px-3 py-1 rounded bg-emerald-600 text-white"
                  >
                    Approve
                  </button>
                )}
                {r.status === "Approved" && (
                  <button
                    type="button"
                    onClick={() => actionMutation.mutate({ id: r.id, op: "execute" })}
                    className="inline-flex items-center gap-1 px-3 py-1 rounded bg-indigo-600 text-white"
                  >
                    <Play className="w-3 h-3" /> Execute
                  </button>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4">
      <div className="text-xs uppercase text-slate-500">{label}</div>
      <div className="text-2xl font-bold mt-1">{value}</div>
    </div>
  );
}
