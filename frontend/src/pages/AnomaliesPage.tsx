import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, BrainCircuit, Sparkles } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { AnomalyRecord, EarlyWarning } from "../types/api";

export function AnomaliesPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<AnomalyRecord | null>(null);

  const anomaliesQuery = useQuery({
    queryKey: ["anomalies", activeOrg?.id],
    queryFn: () =>
      apiRequest<AnomalyRecord[]>(
        `/organizations/${activeOrg!.id}/reliability/anomalies`
      ),
    enabled: Boolean(activeOrg),
  });

  const warningsQuery = useQuery({
    queryKey: ["early-warnings", activeOrg?.id],
    queryFn: () =>
      apiRequest<EarlyWarning[]>(
        `/organizations/${activeOrg!.id}/reliability/early-warnings`
      ),
    enabled: Boolean(activeOrg),
  });

  const detectMutation = useMutation({
    mutationFn: () =>
      apiRequest<{ anomalies_detected: number; incidents_affected: number }>(
        `/organizations/${activeOrg!.id}/reliability/anomalies/detect`,
        {
          method: "POST",
          body: JSON.stringify({
            min_observations: 3,
            cooldown_seconds: 60,
            z_threshold: 2.5,
            auto_correlate: true,
          }),
        }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["anomalies", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["incidents", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["alerts", activeOrg?.id] });
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">AI Anomaly Detection & Early Warnings</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Hybrid Robust Z-Score + Isolation Forest detection with cooldowns and trend warnings.
          </p>
        </div>
        <button
          type="button"
          onClick={() => detectMutation.mutate()}
          disabled={detectMutation.isPending}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
        >
          <Sparkles className="w-4 h-4" />
          {detectMutation.isPending ? "Scanning..." : "Run Anomaly Detection"}
        </button>
      </div>

      {(warningsQuery.data ?? []).length > 0 && (
        <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-5 space-y-2">
          <h2 className="text-sm font-semibold text-amber-400 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" />
            Early Failure Indicator Warnings (Potential Developing Risks)
          </h2>
          {(warningsQuery.data ?? []).map((w, idx) => (
            <div key={idx} className="text-xs text-slate-200">
              <strong>{w.service_name}</strong> ({w.metric_name}): {w.message}
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
          <h2 className="text-base font-semibold mb-4 flex items-center gap-2">
            <BrainCircuit className="w-4 h-4 text-indigo-500" />
            Detected Anomalies
          </h2>
          {(anomaliesQuery.data ?? []).length === 0 ? (
            <p className="text-sm text-slate-500">
              No anomalies recorded yet. Inject a fault in Infra & Demo Mesh and click Run Anomaly Detection.
            </p>
          ) : (
            <div className="space-y-2.5">
              {(anomaliesQuery.data ?? []).map((a) => (
                <button
                  key={a.id}
                  type="button"
                  onClick={() => setSelected(a)}
                  className={`w-full text-left p-3.5 rounded-lg border transition-colors ${
                    selected?.id === a.id
                      ? "border-indigo-500 bg-indigo-500/10"
                      : "border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/40"
                  }`}
                >
                  <div className="flex items-center justify-between text-sm font-medium">
                    <span>
                      [{a.severity}] {a.service_name} — {a.category}
                    </span>
                    <span className="font-mono text-xs text-indigo-400">
                      score: {a.anomaly_score}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    {a.metric_name}: observed {a.observed_value} vs baseline {a.expected_baseline} •{" "}
                    {a.model_version}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
          <h2 className="text-base font-semibold mb-3">Supporting Evidence</h2>
          {!selected ? (
            <p className="text-sm text-slate-500">Select an anomaly to inspect model evidence.</p>
          ) : (
            <pre className="text-xs font-mono bg-slate-100 dark:bg-slate-950 p-3 rounded-lg overflow-x-auto">
              {JSON.stringify(JSON.parse(selected.supporting_evidence_json || "{}"), null, 2)}
            </pre>
          )}
        </div>
      </div>
    </div>
  );
}
