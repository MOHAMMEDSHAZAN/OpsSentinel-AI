import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { GitBranch, MessageSquarePlus, Plus, ShieldAlert, Wrench } from "lucide-react";
import { Link } from "react-router-dom";
import {
  ChartCard,
  EvidencePanel,
  OrgRequiredBanner,
  PageHeader,
  StatusPill,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { Incident, IncidentEvent, RootCauseReport } from "../types/api";

type TabKey = "overview" | "timeline" | "evidence" | "root_cause" | "recovery";

const NEXT_STATUSES: Record<string, string[]> = {
  detected: ["acknowledged", "investigating"],
  acknowledged: ["investigating", "mitigating"],
  investigating: ["mitigating", "resolved"],
  mitigating: ["resolved"],
  resolved: ["closed", "investigating"],
  closed: ["investigating"],
};

export function IncidentsPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<TabKey>("overview");
  const [title, setTitle] = useState("");
  const [severity, setSeverity] = useState("P2");
  const [servicesCsv, setServicesCsv] = useState("order-service");
  const [commentBody, setCommentBody] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const incidentsQuery = useQuery({
    queryKey: ["incidents", activeOrg?.id, statusFilter],
    queryFn: () => {
      const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
      return apiRequest<Incident[]>(`/organizations/${activeOrg!.id}/reliability/incidents${qs}`);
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
      apiRequest<Incident>(`/organizations/${activeOrg!.id}/reliability/incidents/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["incidents", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["incident-timeline", activeOrg?.id, selectedId] });
    },
  });

  const runRcaMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest<RootCauseReport>(`/organizations/${activeOrg!.id}/reliability/incidents/${id}/rca`, {
        method: "POST",
      }),
    onSuccess: () => {
      setActiveTab("root_cause");
      void queryClient.invalidateQueries({ queryKey: ["incident-rca", activeOrg?.id, selectedId] });
    },
  });

  const commentMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/organizations/${activeOrg!.id}/reliability/incidents/${id}/comments`, {
        method: "POST",
        body: JSON.stringify({ body: commentBody }),
      }),
    onSuccess: () => {
      setCommentBody("");
      void queryClient.invalidateQueries({ queryKey: ["incident-timeline", activeOrg?.id, selectedId] });
    },
  });

  if (!activeOrg) return <OrgRequiredBanner />;

  const incidents = incidentsQuery.data ?? [];
  const selected = incidents.find((i) => i.id === selectedId) ?? incidents[0] ?? null;
  const timeline = timelineQuery.data ?? [];
  const rcaReports = rcaQuery.data ?? [];
  const latestRca = rcaReports[0] ?? null;

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    createMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Incident Management & Hybrid RCA"
        subtitle="Investigate active incidents with timeline correlation, evidence panels, BFS/DFS root cause ranking, and recovery links"
        actions={
          <select
            aria-label="Filter incident status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="ops-input text-xs"
          >
            <option value="">All Statuses</option>
            <option value="detected">Detected</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="investigating">Investigating</option>
            <option value="mitigating">Mitigating</option>
            <option value="resolved">Resolved</option>
            <option value="closed">Closed</option>
          </select>
        }
      />

      {/* Create Incident */}
      <form onSubmit={handleCreate} className="ops-card p-4 flex flex-wrap gap-3 items-center">
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Incident title (e.g. Order service latency spike)"
          required
          className="ops-input flex-1 min-w-[220px]"
        />
        <select
          aria-label="Incident severity"
          value={severity}
          onChange={(e) => setSeverity(e.target.value)}
          className="ops-input"
        >
          <option value="P1">P1 - Critical</option>
          <option value="P2">P2 - High</option>
          <option value="P3">P3 - Medium</option>
          <option value="P4">P4 - Low</option>
        </select>
        <input
          value={servicesCsv}
          onChange={(e) => setServicesCsv(e.target.value)}
          placeholder="Affected services (comma-separated)"
          className="ops-input w-56"
        />
        <button type="submit" disabled={createMutation.isPending} className="ops-btn-primary text-xs">
          <Plus className="w-3.5 h-3.5" /> Create Incident
        </button>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Incident Queue */}
        <ChartCard
          className="lg:col-span-4"
          title="Incident Queue"
          subtitle={`${incidents.length} incidents`}
        >
          <div className="divide-y divide-[var(--ops-border)] max-h-[540px] overflow-y-auto">
            {incidents.map((inc) => (
              <button
                key={inc.id}
                type="button"
                onClick={() => setSelectedId(inc.id)}
                className={`w-full text-left py-3 px-2.5 rounded-lg transition-colors ${
                  selected?.id === inc.id
                    ? "bg-sky-500/10 border border-sky-500/30"
                    : "hover:bg-[var(--ops-bg-elevated)]"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold truncate">{inc.title}</span>
                  <StatusPill label={inc.severity} />
                </div>
                <div className="mt-1.5 flex items-center justify-between text-[11px] text-[#94A3B8]">
                  <StatusPill label={inc.status} />
                  <span className="tabular-nums">{new Date(inc.detected_at).toLocaleTimeString()}</span>
                </div>
              </button>
            ))}
            {incidents.length === 0 && (
              <p className="py-8 text-center text-xs text-[#94A3B8]">No incidents recorded.</p>
            )}
          </div>
        </ChartCard>

        {/* Workspace */}
        <div className="lg:col-span-8 space-y-4">
          {!selected ? (
            <div className="ops-card p-10 text-center text-xs text-[#94A3B8]">
              <ShieldAlert className="w-8 h-8 mx-auto mb-2 opacity-50" />
              Select or create an incident to open the investigation workspace.
            </div>
          ) : (
            <div className="ops-card p-5 space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--ops-border)] pb-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-base font-semibold">{selected.title}</h2>
                    <StatusPill label={selected.severity} />
                    <StatusPill label={selected.status} />
                  </div>
                  <p className="mt-1 text-xs text-[#94A3B8]">
                    Detected: {new Date(selected.detected_at).toLocaleString()} • Affected:{" "}
                    <span className="font-mono text-[#CBD5E1]">
                      {selected.affected_services_json || "unspecified"}
                    </span>
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {(NEXT_STATUSES[selected.status] ?? []).map((ns) => (
                    <button
                      key={ns}
                      type="button"
                      onClick={() => transitionMutation.mutate({ id: selected.id, nextStatus: ns })}
                      className="ops-btn-secondary py-1 px-2.5 text-xs capitalize"
                    >
                      Mark {ns}
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => runRcaMutation.mutate(selected.id)}
                    className="ops-btn-primary py-1 px-3 text-xs"
                  >
                    <GitBranch className="w-3.5 h-3.5" /> Run Hybrid RCA
                  </button>
                </div>
              </div>

              {/* Workspace Tabs */}
              <div className="flex flex-wrap gap-1 border-b border-[var(--ops-border)] pb-2">
                {(
                  [
                    ["overview", "Overview"],
                    ["timeline", "Timeline"],
                    ["evidence", "Evidence"],
                    ["root_cause", "Root Cause"],
                    ["recovery", "Recovery"],
                  ] as [TabKey, string][]
                ).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setActiveTab(key)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                      activeTab === key
                        ? "bg-sky-500/15 text-[#38BDF8] border border-sky-500/30"
                        : "text-[#94A3B8] hover:text-[var(--ops-text-primary)]"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              {activeTab === "overview" && (
                <div className="space-y-4 text-xs">
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div className="ops-elevated p-3">
                      <div className="text-[#94A3B8]">Severity</div>
                      <div className="mt-1 font-semibold">{selected.severity}</div>
                    </div>
                    <div className="ops-elevated p-3">
                      <div className="text-[#94A3B8]">Lifecycle State</div>
                      <div className="mt-1 font-semibold capitalize">{selected.status}</div>
                    </div>
                    <div className="ops-elevated p-3">
                      <div className="text-[#94A3B8]">RCA Reports</div>
                      <div className="mt-1 font-semibold tabular-nums">{rcaReports.length} generated</div>
                    </div>
                  </div>
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      if (commentBody.trim()) commentMutation.mutate(selected.id);
                    }}
                    className="flex gap-2"
                  >
                    <input
                      value={commentBody}
                      onChange={(e) => setCommentBody(e.target.value)}
                      placeholder="Add investigation note..."
                      className="ops-input flex-1"
                    />
                    <button type="submit" className="ops-btn-secondary text-xs">
                      <MessageSquarePlus className="w-3.5 h-3.5" /> Add Note
                    </button>
                  </form>
                </div>
              )}

              {activeTab === "timeline" && (
                <div className="space-y-2 max-h-72 overflow-y-auto">
                  {timeline.length === 0 ? (
                    <p className="text-xs text-[#94A3B8]">No timeline events recorded yet.</p>
                  ) : (
                    timeline.map((ev) => (
                      <div key={ev.id} className="ops-elevated p-3 flex items-start justify-between gap-2 text-xs">
                        <div>
                          <div className="font-medium">{ev.event_type}</div>
                          <div className="text-[#94A3B8] mt-0.5">{ev.message}</div>
                        </div>
                        <span className="font-mono text-[11px] text-[#94A3B8] shrink-0">
                          {new Date(ev.created_at).toLocaleTimeString()}
                        </span>
                      </div>
                    ))
                  )}
                </div>
              )}

              {activeTab === "evidence" && (
                <EvidencePanel
                  title="Correlated Telemetry & Graph Evidence"
                  distinction="Distinguishes confirmed records vs inferred graph relationships"
                  items={[
                    { label: "Affected Services", value: selected.affected_services_json || "none", kind: "confirmed" },
                    { label: "Timeline Events", value: `${timeline.length} recorded`, kind: "confirmed" },
                    { label: "RCA Hypotheses", value: `${rcaReports.length} report(s)`, kind: latestRca ? "inferred" : "confirmed" },
                  ]}
                />
              )}

              {activeTab === "root_cause" && (
                <div className="space-y-3 text-xs">
                  {!latestRca ? (
                    <p className="text-[#94A3B8]">Click &ldquo;Run Hybrid RCA&rdquo; above to compute graph + temporal root cause candidates.</p>
                  ) : (
                    <>
                      <div className="ops-elevated p-3.5 border-l-4 border-[#38BDF8]">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-[#38BDF8]">
                            Suspected Root Cause: {latestRca.most_likely_root_cause}
                          </span>
                          <span className="font-mono text-[11px] text-[#94A3B8]">
                            Confidence: {latestRca.confidence_label} (inferred)
                          </span>
                        </div>
                        <p className="mt-1.5 text-[#CBD5E1]">{latestRca.summary}</p>
                      </div>
                      <EvidencePanel
                        title="Supporting Evidence & Blast Radius"
                        items={[
                          { label: "Blast Radius", value: latestRca.blast_radius_json || "isolated", kind: "inferred" },
                          { label: "Status", value: "Suspected (awaiting human confirmation)", kind: "inferred" },
                        ]}
                      />
                    </>
                  )}
                </div>
              )}

              {activeTab === "recovery" && (
                <div className="ops-elevated p-4 space-y-3 text-xs">
                  <div className="flex items-center gap-2 font-semibold">
                    <Wrench className="h-4 w-4 text-[#34D399]" />
                    <span>Recommended Safe Recovery Actions</span>
                  </div>
                  <p className="text-[#94A3B8]">
                    Recovery execution is restricted to approved runbooks and dry-run plans for explicitly registered local demo targets.
                  </p>
                  <Link to="/remediation" className="ops-btn-primary inline-flex text-xs">
                    Open Safe Remediation Center →
                  </Link>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
