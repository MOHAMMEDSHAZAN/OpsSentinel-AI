import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Flag, Plus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { FeatureFlag } from "../types/api";

export function FeatureFlagsPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [key, setKey] = useState("");
  const [environment, setEnvironment] = useState("production");
  const [rollout, setRollout] = useState(10);

  const flagsQuery = useQuery({
    queryKey: ["feature-flags", activeOrg?.id],
    queryFn: () =>
      apiRequest<FeatureFlag[]>(
        `/organizations/${activeOrg!.id}/delivery/feature-flags`
      ),
    enabled: Boolean(activeOrg),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest<FeatureFlag>(
        `/organizations/${activeOrg!.id}/delivery/feature-flags`,
        {
          method: "POST",
          body: JSON.stringify({
            key,
            environment,
            is_enabled: true,
            rollout_percent: rollout,
          }),
        }
      ),
    onSuccess: () => {
      setKey("");
      void queryClient.invalidateQueries({ queryKey: ["feature-flags", activeOrg?.id] });
    },
  });

  const toggleMutation = useMutation({
    mutationFn: (flag: FeatureFlag) =>
      apiRequest<FeatureFlag>(
        `/organizations/${activeOrg!.id}/delivery/feature-flags/${flag.id}`,
        {
          method: "PATCH",
          body: JSON.stringify({ is_enabled: !flag.is_enabled }),
        }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["feature-flags", activeOrg?.id] });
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
        <h1 className="text-2xl font-bold">Release Feature Flags</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Environment-scoped boolean flags and rollout percentages with full change audit history.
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
          pattern="^[a-z0-9_.-]+$"
          value={key}
          onChange={(e) => setKey(e.target.value)}
          placeholder="flag_key (lowercase)"
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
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
        <input
          type="number"
          min={0}
          max={100}
          value={rollout}
          onChange={(e) => setRollout(Number(e.target.value))}
          className="w-24 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
        >
          Create Flag
        </button>
      </form>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-3">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <Flag className="w-4 h-4 text-indigo-500" />
          Flags ({(flagsQuery.data ?? []).length})
        </h2>
        {(flagsQuery.data ?? []).map((f) => (
          <div
            key={f.id}
            className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800 flex items-center justify-between text-sm"
          >
            <div>
              <div className="font-mono font-semibold">{f.key}</div>
              <div className="text-xs text-slate-500">
                {f.environment} • rollout: {f.rollout_percent}%
              </div>
            </div>
            <button
              type="button"
              onClick={() => toggleMutation.mutate(f)}
              className={`px-3 py-1 rounded-full text-xs font-medium ${
                f.is_enabled
                  ? "bg-emerald-500/15 text-emerald-400"
                  : "bg-slate-500/15 text-slate-400"
              }`}
            >
              {f.is_enabled ? "Enabled" : "Disabled"}
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
