import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, Plus, Search } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { KnowledgeEntry, KnowledgeSearchMatch } from "../types/api";

export function KnowledgeBasePage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [queryText, setQueryText] = useState("");
  const [title, setTitle] = useState("");
  const [serviceName, setServiceName] = useState("");
  const [errorPattern, setErrorPattern] = useState("");
  const [rootCause, setRootCause] = useState("");
  const [resolution, setResolution] = useState("");

  const entriesQuery = useQuery({
    queryKey: ["kb", activeOrg?.id],
    queryFn: () =>
      apiRequest<KnowledgeEntry[]>(
        `/organizations/${activeOrg!.id}/reliability/knowledge-base`
      ),
    enabled: Boolean(activeOrg),
  });

  const searchQuery = useQuery({
    queryKey: ["kb-search", activeOrg?.id, queryText],
    queryFn: () =>
      apiRequest<KnowledgeSearchMatch[]>(
        `/organizations/${activeOrg!.id}/reliability/knowledge-base/search?q=${encodeURIComponent(
          queryText.trim()
        )}`
      ),
    enabled: Boolean(activeOrg && queryText.trim().length >= 2),
  });

  const addMutation = useMutation({
    mutationFn: () =>
      apiRequest<KnowledgeEntry>(
        `/organizations/${activeOrg!.id}/reliability/knowledge-base`,
        {
          method: "POST",
          body: JSON.stringify({
            title,
            service_name: serviceName,
            error_pattern: errorPattern,
            confirmed_root_cause: rootCause,
            resolution_procedure: resolution,
          }),
        }
      ),
    onSuccess: () => {
      setTitle("");
      setServiceName("");
      setErrorPattern("");
      setRootCause("");
      setResolution("");
      void queryClient.invalidateQueries({ queryKey: ["kb", activeOrg?.id] });
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    addMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Historical Incident Knowledge Base</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Store confirmed root causes and retrieve similar past incidents via TF-IDF cosine similarity.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3">
        <div className="relative">
          <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
          <input
            type="text"
            value={queryText}
            onChange={(e) => setQueryText(e.target.value)}
            placeholder="Search similar past incidents (e.g. payment 503 timeout)..."
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
          />
        </div>
        {(searchQuery.data ?? []).map((m) => (
          <div key={m.id} className="p-3 rounded-lg bg-indigo-500/10 border border-indigo-500/30 text-xs">
            <div className="flex justify-between font-semibold">
              <span>{m.title} ({m.service_name})</span>
              <span>similarity: {(m.similarity_score * 100).toFixed(1)}%</span>
            </div>
            <div className="mt-1">Root cause: {m.confirmed_root_cause}</div>
            <div>Resolution: {m.resolution_procedure}</div>
          </div>
        ))}
      </div>

      <form
        onSubmit={handleSubmit}
        className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3"
      >
        <h2 className="text-base font-semibold flex items-center gap-2">
          <Plus className="w-4 h-4 text-indigo-500" />
          Record Confirmed Incident Resolution
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <input
            type="text"
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Incident title"
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <input
            type="text"
            required
            value={serviceName}
            onChange={(e) => setServiceName(e.target.value)}
            placeholder="Service name"
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <input
            type="text"
            required
            value={errorPattern}
            onChange={(e) => setErrorPattern(e.target.value)}
            placeholder="Error pattern"
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <input
            type="text"
            required
            value={rootCause}
            onChange={(e) => setRootCause(e.target.value)}
            placeholder="Confirmed root cause"
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
        </div>
        <div className="flex gap-3">
          <input
            type="text"
            required
            value={resolution}
            onChange={(e) => setResolution(e.target.value)}
            placeholder="Resolution procedure"
            className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <button
            type="submit"
            className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
          >
            Save Entry
          </button>
        </div>
      </form>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-3">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <BookOpen className="w-4 h-4 text-indigo-500" />
          Knowledge Entries ({(entriesQuery.data ?? []).length})
        </h2>
        {(entriesQuery.data ?? []).map((e) => (
          <div key={e.id} className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800 text-sm">
            <div className="font-semibold">{e.title} • {e.service_name}</div>
            <div className="text-xs text-slate-400 mt-1">
              Root cause: {e.confirmed_root_cause} | Procedure: {e.resolution_procedure}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
