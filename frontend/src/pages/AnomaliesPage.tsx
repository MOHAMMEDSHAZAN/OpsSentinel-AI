import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, BrainCircuit, Sparkles } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChartCard, MetricCard, OrgRequiredBanner, PageHeader, StatusPill } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { AnomalyRecord, EarlyWarning } from "../types/api";

export function AnomaliesPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<AnomalyRecord | null>(null);

  const anomaliesQuery = useQuery({
    queryKey: ["anomalies", activeOrg?.id],
    queryFn: () => apiRequest<AnomalyRecord[]>(`/organizations/${activeOrg!.id}/reliability/anomalies`),
    enabled: Boolean(activeOrg),
  });

  const warningsQuery = useQuery({
    queryKey: ["early-warnings", activeOrg?.id],
    queryFn: () => apiRequest<EarlyWarning[]>(`/organizations/${activeOrg!.id}/reliability/early-warnings`),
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
      void queryClient.invalidateQueries({ queryKey: ["early-warnings", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["incidents", activeOrg?.id] });
    },
  });

  const anomalies = anomaliesQuery.data ?? [];
  const warnings = warningsQuery.data ?? [];
  const highPriority = anomalies.filter((a) => ["critical", "high"].includes(a.severity.toLowerCase()));

  const timelineData = useMemo(
    () =>
      anomalies.slice(0, 30).map((a, idx) => ({
        idx: idx + 1,
        score: Number(a.anomaly_score.toFixed(3)),
        observed: Number(a.observed_value.toFixed(2)),
        expected: Number(a.expected_baseline.toFixed(2)),
      })),
    [anomalies]
  );

  if (!activeOrg) return <OrgRequiredBanner />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Anomaly Detection & Early Warnings"
        subtitle="Six-model statistical & ML anomaly detection with cooldown hysteresis and early trend warnings"
        actions={
          <button
            type="button"
            onClick={() => detectMutation.mutate()}
            disabled={detectMutation.isPending}
            className="ops-btn-primary text-xs"
          >
            <Sparkles className="w-3.5 h-3.5" />
            {detectMutation.isPending ? "Running Detection..." : "Run Anomaly Detection"}
          </button>
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetricCard label="Detected Anomalies" value={anomalies.length} icon={<Sparkles className="h-4 w-4" />} tone="accent" />
        <MetricCard label="High-Priority Anomalies" value={highPriority.length} icon={<AlertTriangle className="h-4 w-4" />} tone="critical" />
        <MetricCard label="Early Failure Warnings" value={warnings.length} subtext="Potential risk trends (not guarantees)" icon={<BrainCircuit className="h-4 w-4" />} tone="warning" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard title="Observed vs Expected Baseline" subtitle="Recent anomaly observations against expected baseline">
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={timelineData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#263449" />
                <XAxis dataKey="idx" tick={{ fontSize: 10, fill: "#94A3B8" }} />
                <YAxis tick={{ fontSize: 10, fill: "#94A3B8" }} />
                <Tooltip contentStyle={{ backgroundColor: "#111C2E", borderColor: "#263449", fontSize: 12 }} />
                <Bar dataKey="observed" name="Observed" fill="#F87171" radius={[3, 3, 0, 0]} />
                <Bar dataKey="expected" name="Baseline" fill="#38BDF8" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard title="Anomaly Score Distribution" subtitle="Unbounded model/statistical anomaly scores">
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" stroke="#263449" />
                <XAxis dataKey="idx" name="Sample" tick={{ fontSize: 10, fill: "#94A3B8" }} />
                <YAxis dataKey="score" name="Score" tick={{ fontSize: 10, fill: "#94A3B8" }} />
                <Tooltip contentStyle={{ backgroundColor: "#111C2E", borderColor: "#263449", fontSize: 12 }} />
                <Scatter data={timelineData} fill="#818CF8" />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      <ChartCard title="Anomaly Detections" subtitle="Click a row to inspect model/rule version and evidence">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-[var(--ops-border)] text-left text-[#94A3B8]">
                <th className="pb-2 font-medium">Service</th>
                <th className="pb-2 font-medium">Category</th>
                <th className="pb-2 font-medium">Observed / Baseline</th>
                <th className="pb-2 font-medium">Score</th>
                <th className="pb-2 font-medium">Severity</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--ops-border)]">
              {anomalies.map((a) => (
                <tr
                  key={a.id}
                  onClick={() => setSelected(a)}
                  className="cursor-pointer hover:bg-[var(--ops-bg-elevated)]/60"
                >
                  <td className="py-2.5 pr-3 font-medium">{a.service_name}</td>
                  <td className="py-2.5 pr-3">{a.category}</td>
                  <td className="py-2.5 pr-3 font-mono tabular-nums">
                    {a.observed_value.toFixed(2)} / {a.expected_baseline.toFixed(2)}
                  </td>
                  <td className="py-2.5 pr-3 font-mono tabular-nums">{a.anomaly_score.toFixed(3)}</td>
                  <td className="py-2.5"><StatusPill label={a.severity} /></td>
                </tr>
              ))}
              {anomalies.length === 0 && (
                <tr>
                  <td colSpan={5} className="py-8 text-center text-[#94A3B8]">
                    No anomalies detected yet. Generate telemetry and run detection.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        {selected && (
          <div className="mt-4 ops-elevated p-3 text-xs space-y-1">
            <div className="font-semibold">Selected Anomaly Detail ({selected.model_version})</div>
            <div className="text-[#CBD5E1] font-mono break-all">
              {selected.supporting_evidence_json || "No additional evidence JSON"}
            </div>
          </div>
        )}
      </ChartCard>
    </div>
  );
}
