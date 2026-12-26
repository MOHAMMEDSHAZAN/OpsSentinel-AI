import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Cpu, FlaskConical } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { ModelVersion } from "../types/api";

export function ModelTrainingPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [version, setVersion] = useState("v1");
  const [expResult, setExpResult] = useState<{
    scenarios_run: number;
    top1_accuracy: number;
    top3_accuracy: number;
  } | null>(null);

  const modelsQuery = useQuery({
    queryKey: ["ml-models", activeOrg?.id],
    queryFn: () =>
      apiRequest<ModelVersion[]>(
        `/organizations/${activeOrg!.id}/reliability/ml/models`
      ),
    enabled: Boolean(activeOrg),
  });

  const trainMutation = useMutation({
    mutationFn: () =>
      apiRequest<ModelVersion[]>(
        `/organizations/${activeOrg!.id}/reliability/ml/train`,
        {
          method: "POST",
          body: JSON.stringify({
            metric_name: "api_latency_ms",
            version,
            contamination: 0.1,
          }),
        }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["ml-models", activeOrg?.id] });
    },
  });

  const experimentMutation = useMutation({
    mutationFn: () =>
      apiRequest<{ scenarios_run: number; top1_accuracy: number; top3_accuracy: number }>(
        `/organizations/${activeOrg!.id}/reliability/experiments/run`,
        { method: "POST" }
      ),
    onSuccess: (res) => setExpResult(res),
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">ML Training & Evaluation</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Chronological train/test evaluation comparing baselines against Isolation Forest, LOF & Random Forest.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <input
            type="text"
            value={version}
            onChange={(e) => setVersion(e.target.value)}
            className="w-20 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
            placeholder="v1"
          />
          <button
            type="button"
            onClick={() => trainMutation.mutate()}
            disabled={trainMutation.isPending}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
          >
            <Cpu className="w-4 h-4" />
            {trainMutation.isPending ? "Training..." : "Train & Evaluate"}
          </button>
          <button
            type="button"
            onClick={() => experimentMutation.mutate()}
            disabled={experimentMutation.isPending}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-sm font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <FlaskConical className="w-4 h-4" />
            {experimentMutation.isPending ? "Running..." : "Run RCA Benchmark"}
          </button>
        </div>
      </div>

      {expResult && (
        <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-sm">
          Controlled Experiment Suite ({expResult.scenarios_run} fault scenarios): Top-1 RCA Accuracy:{" "}
          <strong>{(expResult.top1_accuracy * 100).toFixed(1)}%</strong> • Top-3 RCA Accuracy:{" "}
          <strong>{(expResult.top3_accuracy * 100).toFixed(1)}%</strong>
        </div>
      )}

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="border-b border-slate-200 dark:border-slate-800 text-xs uppercase text-slate-500">
            <tr>
              <th className="py-2.5 pr-4">Model</th>
              <th className="py-2.5 pr-4">Version</th>
              <th className="py-2.5 pr-4">Precision</th>
              <th className="py-2.5 pr-4">Recall</th>
              <th className="py-2.5 pr-4">F1</th>
              <th className="py-2.5 pr-4">PR-AUC</th>
              <th className="py-2.5 pr-4">FPR</th>
              <th className="py-2.5">Latency (ms)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {(modelsQuery.data ?? []).map((m) => (
              <tr key={m.id}>
                <td className="py-2.5 pr-4 font-medium">{m.model_name}</td>
                <td className="py-2.5 pr-4 font-mono text-xs">{m.version}</td>
                <td className="py-2.5 pr-4">{m.precision ?? "-"}</td>
                <td className="py-2.5 pr-4">{m.recall ?? "-"}</td>
                <td className="py-2.5 pr-4">{m.f1_score ?? "-"}</td>
                <td className="py-2.5 pr-4">{m.pr_auc ?? "-"}</td>
                <td className="py-2.5 pr-4">{m.false_positive_rate ?? "-"}</td>
                <td className="py-2.5">{m.detection_latency_ms ?? "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
