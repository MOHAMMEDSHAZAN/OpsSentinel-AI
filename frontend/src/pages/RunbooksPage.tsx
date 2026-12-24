import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookMarked, CheckCircle2, Lock, Plus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { RecoveryRunbook, RunbookVersion } from "../types/api";

export function RunbooksPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [actionId, setActionId] = useState("reset_demo_fault");
  const [riskLevel, setRiskLevel] = useState("Low");

  const runbooksQuery = useQuery({
    queryKey: ["runbooks", activeOrg?.id],
    queryFn: () =>
      apiRequest<RecoveryRunbook[]>(
        `/organizations/${activeOrg!.id}/remediation/runbooks`
      ),
    enabled: Boolean(activeOrg),
  });

  const versionsQuery = useQuery({
    queryKey: ["runbook-versions", activeOrg?.id, selectedId],
    queryFn: () =>
      apiRequest<RunbookVersion[]>(
        `/organizations/${activeOrg!.id}/remediation/runbooks/${selectedId}/versions`
      ),
    enabled: Boolean(activeOrg && selectedId),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest<RecoveryRunbook>(
        `/organizations/${activeOrg!.id}/remediation/runbooks`,
        {
          method: "POST",
          body: JSON.stringify({
            name,
            action_id: actionId,
            risk_level: riskLevel,
          }),
        }
      ),
    onSuccess: (rb) => {
      setName("");
      setSelectedId(rb.id);
      void queryClient.invalidateQueries({ queryKey: ["runbooks", activeOrg?.id] });
    },
  });

  const approveVersionMutation = useMutation({
    mutationFn: (versionId: string) =>
      apiRequest<RunbookVersion>(
        `/organizations/${activeOrg!.id}/remediation/runbooks/versions/${versionId}/approve`,
        { method: "POST" }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ["runbook-versions", activeOrg?.id, selectedId],
      });
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const runbooks = runbooksQuery.data ?? [];
  const selected = runbooks.find((r) => r.id === selectedId) ?? runbooks[0] ?? null;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    createMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Versioned Recovery Runbooks</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Allowlisted, typed recovery procedures with immutable approved versions.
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
          minLength={2}
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Runbook name"
          className="flex-1 min-w-[200px] rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <select
          value={actionId}
          onChange={(e) => setActionId(e.target.value)}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="reset_demo_fault">reset_demo_fault</option>
          <option value="verify_demo_health">verify_demo_health</option>
          <option value="restore_demo_version">restore_demo_version</option>
          <option value="restore_demo_flag">restore_demo_flag</option>
          <option value="restore_demo_config">restore_demo_config</option>
          <option value="retry_demo_job">retry_demo_job</option>
        </select>
        <select
          value={riskLevel}
          onChange={(e) => setRiskLevel(e.target.value)}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="Low">Low Risk</option>
          <option value="Medium">Medium Risk</option>
          <option value="High">High Risk</option>
        </select>
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
        >
          Create Runbook
        </button>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-2.5">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <BookMarked className="w-4 h-4 text-indigo-500" />
            Runbook Library ({runbooks.length})
          </h2>
          {runbooks.map((rb) => (
            <button
              key={rb.id}
              type="button"
              onClick={() => setSelectedId(rb.id)}
              className={`w-full text-left p-3 rounded-lg border text-xs ${
                selected?.id === rb.id
                  ? "border-indigo-500 bg-indigo-500/10"
                  : "border-slate-200 dark:border-slate-800"
              }`}
            >
              <div className="font-semibold text-sm">{rb.name}</div>
              <div className="text-slate-400">
                action: {rb.action_id} • risk: {rb.risk_level}
              </div>
            </button>
          ))}
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3">
          <h2 className="text-base font-semibold">Version History</h2>
          {!selected ? (
            <p className="text-sm text-slate-500">Select a runbook to view versions.</p>
          ) : (
            (versionsQuery.data ?? []).map((v) => (
              <div
                key={v.id}
                className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs"
              >
                <div>
                  <div className="font-semibold flex items-center gap-1.5">
                    v{v.version_number} ({v.approval_status})
                    {v.is_immutable && <Lock className="w-3 h-3 text-emerald-400" />}
                  </div>
                  <div className="text-slate-400">{v.expected_outcome}</div>
                </div>
                {v.approval_status === "draft" && (
                  <button
                    type="button"
                    onClick={() => approveVersionMutation.mutate(v.id)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-emerald-600 text-white text-xs"
                  >
                    <CheckCircle2 className="w-3 h-3" /> Approve
                  </button>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
