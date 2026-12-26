import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Play, ShieldAlert, ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type {
  ScannerStatus,
  SecurityFinding,
  SecurityScan,
} from "../types/api";

export function SecurityPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [scanType, setScanType] = useState("secret");
  const [targetPath, setTargetPath] = useState("backend/app");
  const [severityFilter, setSeverityFilter] = useState("");

  const scannersQuery = useQuery({
    queryKey: ["scanners", activeOrg?.id],
    queryFn: () =>
      apiRequest<ScannerStatus[]>(
        `/organizations/${activeOrg!.id}/devsecops/scanners`
      ),
    enabled: Boolean(activeOrg),
  });

  const scansQuery = useQuery({
    queryKey: ["scans", activeOrg?.id],
    queryFn: () =>
      apiRequest<SecurityScan[]>(
        `/organizations/${activeOrg!.id}/devsecops/scans`
      ),
    enabled: Boolean(activeOrg),
  });

  const findingsQuery = useQuery({
    queryKey: ["findings", activeOrg?.id, severityFilter],
    queryFn: () => {
      const qs = severityFilter
        ? `?severity=${encodeURIComponent(severityFilter)}`
        : "";
      return apiRequest<SecurityFinding[]>(
        `/organizations/${activeOrg!.id}/devsecops/findings${qs}`
      );
    },
    enabled: Boolean(activeOrg),
  });

  const runScanMutation = useMutation({
    mutationFn: () =>
      apiRequest<SecurityScan>(
        `/organizations/${activeOrg!.id}/devsecops/scans`,
        {
          method: "POST",
          body: JSON.stringify({
            scan_type: scanType,
            target_path: targetPath,
          }),
        }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["scans", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["findings", activeOrg?.id] });
    },
  });

  const resolveMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiRequest<SecurityFinding>(
        `/organizations/${activeOrg!.id}/devsecops/findings/${id}`,
        {
          method: "PATCH",
          body: JSON.stringify({ status }),
        }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["findings", activeOrg?.id] });
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const handleScan = (e: FormEvent) => {
    e.preventDefault();
    runScanMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">DevSecOps Security Platform</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Secret detection with automatic redaction, SAST, dependency auditing, and prioritized findings.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold mb-3 flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-indigo-500" />
          Scanner Availability
        </h2>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
          {(scannersQuery.data ?? []).map((s) => (
            <div
              key={s.name}
              className="p-2.5 rounded-lg border border-slate-200 dark:border-slate-800"
            >
              <div className="font-semibold">{s.name}</div>
              <div
                className={
                  s.status === "available" ? "text-emerald-400" : "text-amber-400"
                }
              >
                {s.status} ({s.category})
              </div>
            </div>
          ))}
        </div>
      </div>

      <form
        onSubmit={handleScan}
        className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 flex flex-wrap gap-3 items-center"
      >
        <select
          value={scanType}
          onChange={(e) => {
            const val = e.target.value;
            setScanType(val);
            if (val === "dependency") setTargetPath("backend/requirements.txt");
            else setTargetPath("backend/app");
          }}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="secret">Secret Scan</option>
          <option value="sast">SAST Pattern Scan</option>
          <option value="dependency">Dependency Audit (pip-audit)</option>
          <option value="container">Container Image Scan (Trivy)</option>
        </select>
        <input
          type="text"
          value={targetPath}
          onChange={(e) => setTargetPath(e.target.value)}
          placeholder="Workspace relative path"
          className="flex-1 min-w-[200px] rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <button
          type="submit"
          disabled={runScanMutation.isPending}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
        >
          <Play className="w-4 h-4" />
          {runScanMutation.isPending ? "Scanning..." : "Run Scan"}
        </button>
      </form>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-amber-500" />
            Security Findings ({(findingsQuery.data ?? []).length}) • Scans (
            {(scansQuery.data ?? []).length})
          </h2>
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs"
          >
            <option value="">All Severities</option>
            <option value="Critical">Critical</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>
        </div>

        {(findingsQuery.data ?? []).length === 0 ? (
          <p className="text-sm text-slate-500">No security findings recorded.</p>
        ) : (
          <div className="space-y-2.5">
            {(findingsQuery.data ?? []).map((f) => (
              <div
                key={f.id}
                className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800 flex flex-wrap justify-between gap-3 text-xs"
              >
                <div className="space-y-1">
                  <div className="font-semibold text-sm">
                    [{f.severity}] {f.title}{" "}
                    <span className="text-xs font-mono text-indigo-400">
                      (priority {f.priority_score})
                    </span>
                  </div>
                  <div className="text-slate-400">{f.description}</div>
                  <div className="text-slate-500">
                    {f.file_path ?? ""} {f.line_number ? `:${f.line_number}` : ""} • status:{" "}
                    <strong>{f.status}</strong> • occurrences: {f.occurrence_count}
                  </div>
                </div>
                {f.status !== "Resolved" && (
                  <button
                    type="button"
                    onClick={() => resolveMutation.mutate({ id: f.id, status: "Resolved" })}
                    className="self-start px-3 py-1 rounded bg-emerald-600 text-white text-xs"
                  >
                    Mark Resolved
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
