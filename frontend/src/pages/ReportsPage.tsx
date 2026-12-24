import { useQuery } from "@tanstack/react-query";
import { Download, FileSpreadsheet } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest, getStoredTokens } from "../lib/api";
import type { ExecutiveSummary } from "../types/api";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export function ReportsPage() {
  const { activeOrg } = useAuth();

  const summaryQuery = useQuery({
    queryKey: ["executive-summary", activeOrg?.id],
    queryFn: () =>
      apiRequest<ExecutiveSummary>(
        `/organizations/${activeOrg!.id}/enterprise/reports/executive-summary`
      ),
    enabled: Boolean(activeOrg),
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const s = summaryQuery.data;

  const downloadExport = async (ext: "csv" | "pdf") => {
    const { accessToken } = getStoredTokens();
    const res = await fetch(
      `${API_BASE_URL}/organizations/${activeOrg.id}/enterprise/reports/export.${ext}`,
      { headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {} }
    );
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `opssentinel-executive-report.${ext}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Enterprise Reports & Executive Summary</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real operational metrics with tenant-isolated CSV and PDF exports.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => void downloadExport("csv")}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-sm"
          >
            <FileSpreadsheet className="w-4 h-4" /> Export CSV
          </button>
          <button
            type="button"
            onClick={() => void downloadExport("pdf")}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-sm"
          >
            <Download className="w-4 h-4" /> Export PDF
          </button>
        </div>
      </div>

      {s && (
        <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
          <Card label="Open Incidents" value={String(s.open_incidents)} />
          <Card
            label="Critical Security Findings"
            value={String(s.open_critical_security_findings)}
          />
          <Card label="Total Deployments" value={String(s.total_deployments)} />
          <Card
            label="Recorded Cloud Spend"
            value={`$${(s.total_recorded_cost_cents / 100).toFixed(2)}`}
          />
          <Card
            label="Compliant SLOs"
            value={`${s.slo_compliant_count} / ${s.slo_count}`}
          />
          <Card
            label="Data Freshness"
            value={new Date(s.generated_at).toLocaleTimeString()}
          />
        </div>
      )}
    </div>
  );
}

function Card({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
      <div className="text-xs uppercase text-slate-500">{label}</div>
      <div className="text-2xl font-bold mt-1">{value}</div>
    </div>
  );
}
