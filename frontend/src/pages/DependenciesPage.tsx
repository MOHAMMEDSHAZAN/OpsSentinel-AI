import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Network, Plus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { DependencyGraph, ServiceDependency } from "../types/api";

export function DependenciesPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [source, setSource] = useState("");
  const [target, setTarget] = useState("");
  const [depType, setDepType] = useState("http");

  const graphQuery = useQuery({
    queryKey: ["dependencies", activeOrg?.id],
    queryFn: () =>
      apiRequest<DependencyGraph>(
        `/organizations/${activeOrg!.id}/observability/dependencies`
      ),
    enabled: Boolean(activeOrg),
  });

  const addMutation = useMutation({
    mutationFn: () =>
      apiRequest<ServiceDependency>(
        `/organizations/${activeOrg!.id}/observability/dependencies`,
        {
          method: "POST",
          body: JSON.stringify({
            source_service: source,
            target_service: target,
            dependency_type: depType,
          }),
        }
      ),
    onSuccess: () => {
      setSource("");
      setTarget("");
      void queryClient.invalidateQueries({ queryKey: ["dependencies", activeOrg?.id] });
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const graph = graphQuery.data ?? { nodes: [], edges: [] };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    addMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Service Dependency Map</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Automatic trace-inferred and manually registered service relationships.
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
          value={source}
          onChange={(e) => setSource(e.target.value)}
          placeholder="Source service"
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <input
          type="text"
          required
          value={target}
          onChange={(e) => setTarget(e.target.value)}
          placeholder="Target service"
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <select
          value={depType}
          onChange={(e) => setDepType(e.target.value)}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="http">HTTP</option>
          <option value="database">Database</option>
          <option value="cache">Cache</option>
          <option value="queue">Queue</option>
        </select>
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
        >
          Add Dependency
        </button>
      </form>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
        <h2 className="text-base font-semibold mb-4 flex items-center gap-2">
          <Network className="w-4 h-4 text-indigo-500" />
          Discovered Topology ({graph.nodes.length} services, {graph.edges.length} edges)
        </h2>
        {graph.edges.length === 0 ? (
          <p className="text-sm text-slate-500">
            No dependencies yet. Generate demo traffic or add a manual dependency.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {graph.edges.map((edge) => (
              <div
                key={edge.id}
                className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800 flex items-center justify-between text-sm"
              >
                <div>
                  <span className="font-semibold">{edge.source_service}</span>
                  <span className="mx-2 text-slate-400">→</span>
                  <span className="font-semibold">{edge.target_service}</span>
                  <div className="text-xs text-slate-500 mt-0.5">
                    type: {edge.dependency_type}
                  </div>
                </div>
                <span
                  className={`text-xs px-2 py-0.5 rounded-full ${
                    edge.is_inferred
                      ? "bg-sky-500/15 text-sky-400"
                      : "bg-slate-500/15 text-slate-400"
                  }`}
                >
                  {edge.is_inferred ? "Inferred (Traces)" : "Manual"}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
