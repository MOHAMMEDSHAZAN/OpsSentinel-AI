import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileCode2, Plus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { SbomDocument } from "../types/api";

export function SbomPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [manifestPath, setManifestPath] = useState("backend/requirements.txt");
  const [sbomFormat, setSbomFormat] = useState("CycloneDX");

  const sbomQuery = useQuery({
    queryKey: ["sboms", activeOrg?.id],
    queryFn: () =>
      apiRequest<SbomDocument[]>(
        `/organizations/${activeOrg!.id}/devsecops/sbom`
      ),
    enabled: Boolean(activeOrg),
  });

  const generateMutation = useMutation({
    mutationFn: () =>
      apiRequest<SbomDocument>(
        `/organizations/${activeOrg!.id}/devsecops/sbom`,
        {
          method: "POST",
          body: JSON.stringify({
            manifest_path: manifestPath,
            sbom_format: sbomFormat,
          }),
        }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["sboms", activeOrg?.id] });
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    generateMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Software Bill of Materials (SBOM)</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Generate CycloneDX 1.5 and SPDX 2.3 dependency inventories for authorized manifests.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 flex flex-wrap gap-3 items-center"
      >
        <Plus className="w-4 h-4 text-indigo-500" />
        <select
          value={manifestPath}
          onChange={(e) => setManifestPath(e.target.value)}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="backend/requirements.txt">backend/requirements.txt (PyPI)</option>
          <option value="frontend/package.json">frontend/package.json (npm)</option>
        </select>
        <select
          value={sbomFormat}
          onChange={(e) => setSbomFormat(e.target.value)}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="CycloneDX">CycloneDX 1.5</option>
          <option value="SPDX">SPDX 2.3</option>
        </select>
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
        >
          Generate SBOM
        </button>
      </form>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-3">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <FileCode2 className="w-4 h-4 text-indigo-500" />
          Generated SBOM Documents ({(sbomQuery.data ?? []).length})
        </h2>
        {(sbomQuery.data ?? []).map((doc) => (
          <div key={doc.id} className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 space-y-2">
            <div className="flex justify-between text-sm font-semibold">
              <span>
                {doc.sbom_format} • {doc.component_count} components
              </span>
              <span className="text-xs text-slate-400">
                {new Date(doc.generated_at).toLocaleString()}
              </span>
            </div>
            <pre className="text-xs font-mono bg-slate-100 dark:bg-slate-950 p-3 rounded max-h-40 overflow-auto">
              {doc.document_json}
            </pre>
          </div>
        ))}
      </div>
    </div>
  );
}
