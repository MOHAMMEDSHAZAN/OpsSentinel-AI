import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { GitBranch, MessageSquarePlus, Plus, ShieldAlert } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { Incident, IncidentEvent, RootCauseReport } from "../types/api";

export function IncidentsPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [severity, setSeverity] = useState("P2");
  const [servicesCsv, setServicesCsv] = useState("order-service");
  const [commentBody, setCommentBody] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const incidentsQuery = useQuery({
    queryKey: ["incidents", activeOrg?.id, statusFilter],
    queryFn: () => {
      const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
      return apiRequest<Incident[]>(
        `/organizations/${activeOrg!.id}/reliability/incidents${qs}`
      );
    },
    enabled: Boolean(activeOrg),
  });

  const timelineQuery = useQuery({
    queryKey: ["incident-timeline", activeOrg?.id, selectedId],
    queryFn: () =>
      apiRequest<IncidentEvent[]>(
        `/organizations/${activeOrg!.id}/reliability/incidents/${selectedId}/timeline`
      ),
    enabled: Boolean(activeOrg && selectedId),
  });

  const rcaQuery = useQuery({
    queryKey: ["incident-rca", activeOrg?.id, selectedId],
    queryFn: () =>
      apiRequest<RootCauseReport[]>(
        `/organizations/${activeOrg!.id}/reliability/incidents/${selectedId}/rca`
      ),
    enabled: Boolean(activeOrg && selectedId),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest<Incident>(`/organizations/${activeOrg!.id}/reliability/incidents`, {
        method: "POST",
        body: JSON.stringify({
          title,
          severity,
          affected_services: servicesCsv
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
        }),
      }),
    onSuccess: (inc) => {
      setTitle("");
      setSelectedId(inc.id);
      void queryClient.invalidateQueries({ queryKey: ["incidents", activeOrg?.id] });
    },
  });

  const transitionMutation = useMutation({
    mutationFn: ({ id, nextStatus }: { id: string; nextStatus: string }) =>
      apiRequest<Incident>(
        `/organizations/${activeOrg!.id}/reliability/incidents/${id}`,
        {
          method: "PATCH",
          body: JSON.stringify({ status: nextStatus }),
        }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["incidents", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["incident-timeline", activeOrg?.id, selectedId] });
      void queryClient.invalidateQueries({ queryKey: ["analytics", activeOrg?.id] });
    },
  });

  const runRcaMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest<RootCauseReport>(
        `/organizations/${activeOrg!.id}/reliability/incidents/${id}/rca`,
        { method: "POST" }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["incident-rca", activeOrg?.id, selectedId] });
    },
  });

  const commentMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest(
        `/organizations/${activeOrg!.id}/reliability/incidents/${id}/comments`,
        {
          method: "POST",
          body: JSON.stringify({ body: commentBody }),
        }
      ),
    onSuccess: () => {
      setCommentBody("");
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const incidents = incidentsQuery.data ?? [];
  const selected = incidents.find((i) => i.id === selectedId) ?? incidents[0] ?? null;
  const latestRca = (rcaQuery.data ?? [])[0] ?? null;
  const rcaCandidates: Array<{
    service_name: string;
    score: number;
    error_pattern: string;
    supporting_evidence: string[];
    contradictory_evidence: string[];
  }> = latestRca ? JSON.parse(latestRca.candidates_json || "[]") : [];
  const rcaRecommendations: Array<{ type: string; mode: string; action: string }> = latestRca
    ? JSON.parse(latestRca.recommendations_json || "[]")
    : [];

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    createMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Incident Management & Hybrid RCA</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Investigate correlated incidents, run graph + telemetry RCA, and manage lifecycle states.
          </p>
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="Detected">Detected</option>
          <option value="Acknowledged">Acknowledged</option>
          <option value="Investigating">Investigating</option>
          <option value="Mitigating">Mitigating</option>
          <option value="Resolved">Resolved</option>
          <option value="Closed">Closed</option>
        </select>
      </div>

      <form
        onSubmit={handleCreate}
        className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 flex flex-wrap gap-3 items-center"
      >
        <Plus className="w-4 h-4 text-indigo-500" />
        <input
          type="text"
          required
          minLength={3}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Incident title"
          className="flex-1 min-w-[200px] rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <select
          value={severity}
          onChange={(e) => setSeverity(e.target.value)}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="P1">P1 Critical</option>
          <option value="P2">P2 High</option>
          <option value="P3">P3 Medium</option>
          <option value="P4">P4 Low</option>
        </select>
        <input
          type="text"
          value={servicesCsv}
          onChange={(e) => setServicesCsv(e.target.value)}
          placeholder="Affected services (comma-separated)"
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
        >
          Create Incident
        </button>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-2.5">
          <h2 className="text-base font-semibold">Incidents ({incidents.length})</h2>
          {incidents.length === 0 ? (
            <p className="text-sm text-slate-500">No incidents found.</p>
          ) : (
            incidents.map((inc) => (
              <button
                key={inc.id}
                type="button"
                onClick={() => setSelectedId(inc.id)}
                className={`w-full text-left p-3 rounded-lg border transition-colors ${
                  selected?.id === inc.id
                    ? "border-indigo-500 bg-indigo-500/10"
                    : "border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/40"
                }`}
              >
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span className="text-amber-400">{inc.severity}</span>
                  <span>{inc.status}</span>
                </div>
                <div className="text-sm font-medium mt-1">{inc.title}</div>
              </button>
            ))
          )}
        </div>

        <div className="lg:col-span-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-5">
          {!selected ? (
            <p className="text-sm text-slate-500">Select an incident to investigate.</p>
          ) : (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-lg font-bold flex items-center gap-2">
                    <ShieldAlert className="w-5 h-5 text-amber-500" />
                    {selected.title}
                  </h2>
                  <p className="text-xs text-slate-500 mt-1">
                    Status: <strong>{selected.status}</strong> • Affected:{" "}
                    {JSON.parse(selected.affected_services_json || "[]").join(", ") || "N/A"}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {selected.status === "Detected" && (
                    <button
                      type="button"
                      onClick={() =>
                        transitionMutation.mutate({ id: selected.id, nextStatus: "Acknowledged" })
                      }
                      className="px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-500 text-white text-xs font-medium"
                    >
                      Acknowledge
                    </button>
                  )}
                  {["Acknowledged", "Detected", "Investigating", "Mitigating"].includes(selected.status) && (
                    <button
                      type="button"
                      onClick={() =>
                        transitionMutation.mutate({ id: selected.id, nextStatus: "Resolved" })
                      }
                      className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-medium"
                    >
                      Resolve
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => runRcaMutation.mutate(selected.id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium"
                  >
                    <GitBranch className="w-3.5 h-3.5" /> Run Hybrid RCA
                  </button>
                </div>
              </div>

              {latestRca && (
                <div className="p-4 rounded-xl bg-indigo-500/10 border border-indigo-500/30 space-y-3">
                  <div className="text-sm font-semibold">
                    Most Likely Root Cause: {latestRca.most_likely_root_cause}{" "}
                    <span className="text-xs font-normal text-indigo-300">
                      ({latestRca.confidence_label})
                    </span>
                  </div>
                  <p className="text-xs text-slate-300">{latestRca.summary}</p>
                  <div className="space-y-2">
                    {rcaCandidates.map((c) => (
                      <div key={c.service_name} className="p-2.5 rounded bg-slate-950/50 text-xs">
                        <div className="flex justify-between font-semibold">
                          <span>
                            {c.service_name} ({c.error_pattern})
                          </span>
                          <span>score: {c.score}</span>
                        </div>
                        <div className="text-slate-400 mt-1">
                          Evidence: {c.supporting_evidence.join(" | ") || "None"}
                        </div>
                      </div>
                    ))}
                  </div>
                  <div className="text-xs space-y-1">
                    <div className="font-semibold text-emerald-400">
                      Read-Only Recovery Recommendations:
                    </div>
                    {rcaRecommendations.map((r, i) => (
                      <div key={i}>• [{r.type}] {r.action}</div>
                    ))}
                  </div>
                </div>
              )}

              <div className="space-y-2">
                <h3 className="text-sm font-semibold">Timeline</h3>
                {(timelineQuery.data ?? []).map((ev) => (
                  <div key={ev.id} className="text-xs text-slate-400">
                    {new Date(ev.created_at).toLocaleTimeString()} — <strong>{ev.event_type}</strong>:{" "}
                    {ev.message}
                  </div>
                ))}
              </div>

              <div className="flex gap-2">
                <input
                  type="text"
                  value={commentBody}
                  onChange={(e) => setCommentBody(e.target.value)}
                  placeholder="Add investigation note..."
                  className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
                />
                <button
                  type="button"
                  onClick={() => commentBody.trim() && commentMutation.mutate(selected.id)}
                  className="inline-flex items-center gap-1 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-sm"
                >
                  <MessageSquarePlus className="w-4 h-4" /> Note
                </button>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
