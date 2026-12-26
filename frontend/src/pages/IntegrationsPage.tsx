import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Plug, RefreshCw, ShieldAlert } from "lucide-react";
import {
  ChartCard,
  EmptyState,
  LoadingState,
  OrgRequiredBanner,
  PageHeader,
  StatusPill,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { apiRequest, ApiError } from "../lib/api";

interface IntegrationCard {
  provider: string;
  display_name: string;
  mode: string;
  status: string;
  endpoint_url: string | null;
  permissions_summary: string;
  last_checked_at: string | null;
  last_synced_at: string | null;
  last_latency_ms: number | null;
  last_error: string | null;
}

interface CheckRecord {
  id: string;
  provider: string;
  status: string;
  latency_ms: number | null;
  detail: string;
  checked_at: string;
}

interface TimelineEvent {
  id: string;
  timestamp_utc: string;
  source: string;
  severity: string;
  service_name: string;
  title: string;
  detail: string;
  fact_type: string;
  correlation_confidence: number;
  evidence_link: string;
}

function statusTone(status: string): "success" | "warning" | "critical" | "info" | "neutral" {
  if (status === "connected") return "success";
  if (status === "configured_unverified" || status === "degraded" || status === "rate_limited") return "warning";
  if (status === "auth_failed" || status === "unavailable" || status === "invalid_config") return "critical";
  return "neutral";
}

export function IntegrationsPage() {
  const { activeOrg, isPublicDemo } = useAuth();
  const qc = useQueryClient();
  const [provider, setProvider] = useState("opentelemetry");
  const [displayName, setDisplayName] = useState("OpenTelemetry OTLP Collector");
  const [endpointUrl, setEndpointUrl] = useState("");
  const [timelineSearch, setTimelineSearch] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  const statusQuery = useQuery<{ integrations: IntegrationCard[] }>({
    queryKey: ["integrations-status", activeOrg?.id],
    queryFn: () => apiRequest(`/organizations/${activeOrg!.id}/integrations/status`),
    enabled: Boolean(activeOrg),
  });

  const checksQuery = useQuery<CheckRecord[]>({
    queryKey: ["integrations-checks", activeOrg?.id],
    queryFn: () => apiRequest(`/organizations/${activeOrg!.id}/integrations/checks`),
    enabled: Boolean(activeOrg),
  });

  const timelineQuery = useQuery<TimelineEvent[]>({
    queryKey: ["unified-timeline", activeOrg?.id, timelineSearch],
    queryFn: () => {
      const qs = timelineSearch.trim() ? `?search=${encodeURIComponent(timelineSearch.trim())}` : "";
      return apiRequest(`/organizations/${activeOrg!.id}/integrations/timeline${qs}`);
    },
    enabled: Boolean(activeOrg),
  });

  const saveMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/organizations/${activeOrg!.id}/integrations/configs`, {
        method: "POST",
        body: JSON.stringify({
          provider,
          display_name: displayName,
          endpoint_url: endpointUrl.trim() || null,
        }),
      }),
    onSuccess: () => {
      setFormError(null);
      void qc.invalidateQueries({ queryKey: ["integrations-status", activeOrg?.id] });
    },
    onError: (err) => {
      setFormError(err instanceof ApiError ? err.message : "Failed to save integration configuration.");
    },
  });

  const verifyMutation = useMutation({
    mutationFn: (targetProvider: string) =>
      apiRequest(`/organizations/${activeOrg!.id}/integrations/configs/${targetProvider}/verify`, {
        method: "POST",
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["integrations-status", activeOrg?.id] });
      void qc.invalidateQueries({ queryKey: ["integrations-checks", activeOrg?.id] });
    },
  });

  if (!activeOrg) {
    return <OrgRequiredBanner />;
  }

  const handleSave = (e: FormEvent) => {
    e.preventDefault();
    saveMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Integration Health Center"
        subtitle="Authorized read-only connectors, OTLP ingestion status, and unified operational timeline"
        badge={<StatusPill label="read-only & ssrf-guarded" tone="info" />}
        actions={
          <button
            type="button"
            onClick={() => void statusQuery.refetch()}
            className="ops-btn-secondary text-xs"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh Status
          </button>
        }
      />

      {isPublicDemo && (
        <div className="ops-card p-4 border-[#38BDF8]/40 bg-[#38BDF8]/10 flex items-center gap-3 text-xs">
          <ShieldAlert className="w-4 h-4 text-[#38BDF8] shrink-0" />
          <span>
            <strong>Public Demo Mode:</strong> External integration configuration and outbound checks are disabled on the backend (`403 Forbidden`) to protect private infrastructure.
          </span>
        </div>
      )}

      {statusQuery.isLoading ? (
        <LoadingState label="Inspecting integration connectors..." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {(statusQuery.data?.integrations ?? []).map((card) => (
            <div key={card.provider} className="ops-card p-4 flex flex-col justify-between gap-3">
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Plug className="w-4 h-4 text-[#38BDF8]" />
                    <h3 className="text-sm font-semibold">{card.display_name}</h3>
                  </div>
                  <StatusPill label={card.status.replace(/_/g, " ")} tone={statusTone(card.status)} />
                </div>
                <p className="text-xs text-[#64748B] dark:text-[#94A3B8]">{card.permissions_summary}</p>
                {card.last_error && (
                  <p className="text-[11px] text-[#F87171] bg-[#F87171]/10 border border-[#F87171]/25 rounded-md px-2.5 py-1.5">
                    {card.last_error}
                  </p>
                )}
              </div>
              <div className="pt-2 border-t border-[#E2E8F0] dark:border-[#263449] flex items-center justify-between text-[11px] text-[#64748B] dark:text-[#94A3B8]">
                <span className="tabular-nums">
                  {card.last_latency_ms != null ? `${card.last_latency_ms} ms` : "Not checked"}
                </span>
                {card.status !== "not_configured" && !isPublicDemo && (
                  <button
                    type="button"
                    disabled={verifyMutation.isPending}
                    onClick={() => verifyMutation.mutate(card.provider)}
                    className="inline-flex items-center gap-1 text-[#38BDF8] hover:underline font-medium"
                  >
                    <CheckCircle2 className="w-3 h-3" />
                    Verify
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Configure Connector */}
      <ChartCard
        title="Configure Integration Connector"
        subtitle="Connections start as configured_unverified until a live check succeeds"
      >
        <form onSubmit={handleSave} className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
          <div>
            <label htmlFor="int-provider" className="block text-xs font-medium mb-1">Provider</label>
            <select
              id="int-provider"
              value={provider}
              onChange={(e) => setProvider(e.target.value)}
              disabled={isPublicDemo}
              className="ops-input w-full py-2 px-3 text-xs"
            >
              <option value="opentelemetry">OpenTelemetry</option>
              <option value="prometheus">Prometheus (Read-Only)</option>
              <option value="github">GitHub Operations</option>
              <option value="postgresql">PostgreSQL (Read-Only)</option>
              <option value="cloud_billing">Cloud Billing</option>
              <option value="llm">Optional LLM</option>
            </select>
          </div>
          <div>
            <label htmlFor="int-name" className="block text-xs font-medium mb-1">Display Name</label>
            <input
              id="int-name"
              type="text"
              required
              disabled={isPublicDemo}
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              className="ops-input w-full py-2 px-3 text-xs"
            />
          </div>
          <div>
            <label htmlFor="int-url" className="block text-xs font-medium mb-1">Endpoint / DSN (Optional)</label>
            <input
              id="int-url"
              type="text"
              disabled={isPublicDemo}
              value={endpointUrl}
              onChange={(e) => setEndpointUrl(e.target.value)}
              placeholder="https://prom.company.com"
              className="ops-input w-full py-2 px-3 text-xs"
            />
          </div>
          <button type="submit" disabled={isPublicDemo || saveMutation.isPending} className="ops-btn-primary text-xs py-2">
            {saveMutation.isPending ? "Saving..." : "Save Configuration"}
          </button>
        </form>
        {formError && <p className="mt-2 text-xs text-[#F87171]">{formError}</p>}
      </ChartCard>

      {/* Unified Operational Timeline */}
      <ChartCard
        title="Unified Operational Incident Timeline"
        subtitle="UTC-normalized events distinguishing observed facts, inferred correlations, and recommended actions"
        right={
          <input
            type="search"
            value={timelineSearch}
            onChange={(e) => setTimelineSearch(e.target.value)}
            placeholder="Filter timeline..."
            className="ops-input py-1 px-2.5 text-xs w-48"
          />
        }
      >
        {timelineQuery.isLoading ? (
          <LoadingState label="Building unified timeline..." />
        ) : (timelineQuery.data ?? []).length === 0 ? (
          <EmptyState title="No timeline events" description="Ingest OTLP telemetry or run the guided demo to populate multi-source events." />
        ) : (
          <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
            {(timelineQuery.data ?? []).slice(0, 30).map((ev) => (
              <div key={ev.id} className="rounded-lg border border-[#E2E8F0] dark:border-[#263449] p-3 text-xs flex flex-col gap-1">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-medium">
                    <StatusPill label={ev.fact_type.replace(/_/g, " ")} tone={ev.fact_type === "observed_fact" ? "info" : "warning"} />
                    <span>{ev.title}</span>
                  </div>
                  <span className="font-mono text-[11px] text-[#64748B] dark:text-[#94A3B8]">
                    {ev.timestamp_utc.slice(0, 19).replace("T", " ")} UTC
                  </span>
                </div>
                <p className="text-[#475569] dark:text-[#CBD5E1]">{ev.detail}</p>
                <div className="flex items-center gap-3 text-[11px] text-[#64748B] dark:text-[#94A3B8]">
                  <span>Service: {ev.service_name}</span>
                  <span>Source: {ev.source}</span>
                  <span>Severity: {ev.severity}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </ChartCard>

      {/* Check History */}
      {(checksQuery.data ?? []).length > 0 && (
        <ChartCard title="Recent Verification Checks" subtitle="Latest live connection checks">
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left border-b border-[#E2E8F0] dark:border-[#263449] text-[#64748B] dark:text-[#94A3B8]">
                  <th className="py-2 pr-3">Provider</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Latency</th>
                  <th className="py-2 pr-3">Detail</th>
                  <th className="py-2">Checked At</th>
                </tr>
              </thead>
              <tbody>
                {(checksQuery.data ?? []).slice(0, 10).map((chk) => (
                  <tr key={chk.id} className="border-b border-[#E2E8F0]/60 dark:border-[#263449]/60">
                    <td className="py-2 pr-3 font-medium">{chk.provider}</td>
                    <td className="py-2 pr-3"><StatusPill label={chk.status} tone={statusTone(chk.status)} /></td>
                    <td className="py-2 pr-3 tabular-nums">{chk.latency_ms != null ? `${chk.latency_ms} ms` : "-"}</td>
                    <td className="py-2 pr-3">{chk.detail}</td>
                    <td className="py-2 font-mono text-[11px]">{chk.checked_at.slice(0, 19).replace("T", " ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </ChartCard>
      )}
    </div>
  );
}
