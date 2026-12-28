import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  Cloud,
  Gauge,
  Rocket,
  Server,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChartCard, MetricCard, OrgRequiredBanner, PageHeader, StatusPill } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type {
  CloudResource,
  DependencyGraph,
  DeploymentItem,
  Incident as IncidentItem,
  MetricPoint,
  RemediationRequest as RemediationRequestItem,
  SecurityFinding as SecurityFindingItem,
  ServiceItem,
  SloEvaluation,
} from "../types/api";

export function StatusBadge({ status }: { status: string }) {
  return <StatusPill label={status} />;
}

export function DashboardPage() {
  const { activeOrg } = useAuth();
  const orgId = activeOrg?.id;

  const servicesQuery = useQuery({
    queryKey: ["ov-services", orgId],
    queryFn: () => apiRequest<ServiceItem[]>(`/organizations/${orgId}/services`),
    enabled: Boolean(orgId),
  });

  const incidentsQuery = useQuery({
    queryKey: ["ov-incidents", orgId],
    queryFn: () => apiRequest<IncidentItem[]>(`/organizations/${orgId}/reliability/incidents`),
    enabled: Boolean(orgId),
  });

  const findingsQuery = useQuery({
    queryKey: ["ov-findings", orgId],
    queryFn: () => apiRequest<SecurityFindingItem[]>(`/organizations/${orgId}/devsecops/findings`),
    enabled: Boolean(orgId),
    retry: false,
  });

  const metricsQuery = useQuery({
    queryKey: ["ov-metrics", orgId],
    queryFn: () => apiRequest<MetricPoint[]>(`/organizations/${orgId}/observability/metrics?limit=120`),
    enabled: Boolean(orgId),
    retry: false,
  });

  const depsQuery = useQuery({
    queryKey: ["ov-deps", orgId],
    queryFn: () => apiRequest<DependencyGraph>(`/organizations/${orgId}/observability/dependencies`),
    enabled: Boolean(orgId),
    retry: false,
  });

  const deploymentsQuery = useQuery({
    queryKey: ["ov-deployments", orgId],
    queryFn: () => apiRequest<DeploymentItem[]>(`/organizations/${orgId}/delivery/deployments`),
    enabled: Boolean(orgId),
    retry: false,
  });

  const finopsQuery = useQuery({
    queryKey: ["ov-finops", orgId],
    queryFn: () => apiRequest<CloudResource[]>(`/organizations/${orgId}/enterprise/finops/resources`),
    enabled: Boolean(orgId),
    retry: false,
  });

  const slosQuery = useQuery({
    queryKey: ["ov-slos", orgId],
    queryFn: () => apiRequest<SloEvaluation[]>(`/organizations/${orgId}/enterprise/slos`),
    enabled: Boolean(orgId),
    retry: false,
  });

  const remediationQuery = useQuery({
    queryKey: ["ov-remediation", orgId],
    queryFn: () => apiRequest<RemediationRequestItem[]>(`/organizations/${orgId}/remediation/requests`),
    enabled: Boolean(orgId),
    retry: false,
  });

  const services = servicesQuery.data ?? [];
  const incidents = incidentsQuery.data ?? [];
  const findings = findingsQuery.data ?? [];
  const metrics = metricsQuery.data ?? [];
  const deployments = deploymentsQuery.data ?? [];
  const slos = slosQuery.data ?? [];
  const remediations = remediationQuery.data ?? [];
  const finopsResources = finopsQuery.data ?? [];
  const totalCostDollars = finopsResources.reduce((acc, r) => acc + (r.monthly_cost_cents ?? 0) / 100, 0);

  const activeIncidents = incidents.filter((i) => !["resolved", "closed"].includes(i.status));
  const criticalFindings = findings.filter(
    (f) => f.severity === "critical" && !["resolved", "false_positive"].includes(f.status)
  );
  const healthyServices = services.filter((s) => s.status === "healthy").length;
  const availabilityPct =
    services.length > 0 ? ((healthyServices / services.length) * 100).toFixed(1) : "—";

  const timeSeries = useMemo(() => {
    const ordered = [...metrics].reverse();
    const buckets: Record<string, { time: string; throughput: number; latency: number; errorRate: number }> = {};
    for (const m of ordered) {
      const label = new Date(m.recorded_at).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      });
      if (!buckets[label]) {
        buckets[label] = { time: label, throughput: 0, latency: 0, errorRate: 0 };
      }
      if (m.metric_name.includes("throughput") || m.metric_name.includes("rps")) {
        buckets[label].throughput = Number(m.value.toFixed(2));
      } else if (m.metric_name.includes("latency")) {
        buckets[label].latency = Number(m.value.toFixed(2));
      } else if (m.metric_name.includes("error")) {
        buckets[label].errorRate = Number(m.value.toFixed(2));
      }
    }
    return Object.values(buckets).slice(-16);
  }, [metrics]);

  const severityDistribution = useMemo(() => {
    const counts: Record<string, number> = { P1: 0, P2: 0, P3: 0, P4: 0 };
    for (const inc of incidents) {
      const sev = inc.severity?.toUpperCase() || "P3";
      counts[sev] = (counts[sev] ?? 0) + 1;
    }
    return Object.entries(counts).map(([severity, count]) => ({ severity, count }));
  }, [incidents]);

  if (!activeOrg) return <OrgRequiredBanner />;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${activeOrg.name} — Executive Overview`}
        subtitle="Real-time reliability posture, incident activity, deployment safety, FinOps, and SLO compliance"
        badge={
          <div className="flex flex-wrap items-center gap-2">
            <StatusPill label={activeOrg.my_role ?? "member"} tone="accent" />
            <span className="text-[11px] text-[#94A3B8] tabular-nums">
              Updated {new Date(servicesQuery.dataUpdatedAt || Date.now()).toLocaleTimeString()}
            </span>
          </div>
        }
        actions={
          <>
            <Link to="/infrastructure" className="ops-btn-secondary">
              Demo Telemetry
            </Link>
            <Link to="/services" className="ops-btn-primary">
              Register Service
            </Link>
          </>
        }
      />

      {/* Row 1: KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          label="Healthy services"
          value={availabilityPct === "—" ? "—" : `${availabilityPct}%`}
          subtext={`${healthyServices} of ${services.length} registered services healthy`}
          icon={<Activity className="h-4 w-4" />}
          tone="success"
        />
        <MetricCard
          label="Active Incidents"
          value={activeIncidents.length}
          subtext={`${incidents.length} total recorded incidents`}
          icon={<AlertTriangle className="h-4 w-4" />}
          tone={activeIncidents.length > 0 ? "warning" : "success"}
        />
        <MetricCard
          label="Monitored Services"
          value={services.length}
          subtext="Multi-tenant isolated service registry"
          icon={<Server className="h-4 w-4" />}
          tone="accent"
        />
        <MetricCard
          label="Critical Security Findings"
          value={criticalFindings.length}
          subtext={`${findings.length} total DevSecOps findings`}
          icon={<ShieldAlert className="h-4 w-4" />}
          tone={criticalFindings.length > 0 ? "critical" : "success"}
        />
      </div>

      <div className="grid grid-cols-1 2xl:grid-cols-[minmax(0,1fr)_260px] gap-4">
        <section className="ops-card p-4 sm:p-5 min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div>
              <h2 className="text-base font-semibold">Incident workboard</h2>
              <p className="text-xs text-[var(--ops-text-muted)] mt-1">Current organization incidents by lifecycle stage</p>
            </div>
            <Link className="ops-btn-secondary text-xs" to="/incidents">Manage incidents →</Link>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {[
              { title: "Needs triage", items: incidents.filter(i => ["open", "detected", "new"].includes(i.status.toLowerCase())) },
              { title: "Investigating", items: incidents.filter(i => !["open", "detected", "new", "resolved", "closed"].includes(i.status.toLowerCase())) },
              { title: "Resolved", items: incidents.filter(i => ["resolved", "closed"].includes(i.status.toLowerCase())) },
            ].map(column => (
              <div className="ops-board-column space-y-2" key={column.title}>
                <h3 className="flex items-center justify-between gap-2 text-xs font-semibold">
                  {column.title}<span className="text-[var(--ops-text-muted)] tabular-nums">{column.items.length}</span>
                </h3>
                {column.items.length === 0 ? <p className="p-3 text-xs text-[var(--ops-text-muted)]">No incidents in this stage.</p> : column.items.slice(0, 4).map(incident => (
                  <Link to="/incidents" className="ops-board-item block space-y-2" key={incident.id}>
                    <p className="text-sm font-medium break-words">{incident.title}</p>
                    <p className="text-xs text-[var(--ops-text-muted)] line-clamp-2">{incident.description}</p>
                    <div className="flex gap-1.5 flex-wrap"><StatusPill label={incident.severity} /><StatusPill label={incident.status} /></div>
                  </Link>
                ))}
              </div>
            ))}
          </div>
          {incidentsQuery.isPending && <p className="text-xs mt-3 text-[var(--ops-text-muted)]">Loading incidents…</p>}
          {incidentsQuery.isError && <p className="text-xs mt-3 text-rose-400">Unable to load incident records.</p>}
        </section>
        <section className="ops-card p-4 space-y-4">
          <div><h2 className="text-base font-semibold">Service health</h2><p className="text-xs text-[var(--ops-text-muted)] mt-1">Current registry status</p></div>
          <div className="flex justify-center">
            <div className="ops-health-ring" role="img" aria-label={services.length ? healthyServices + " of " + services.length + " services healthy" : "No service data"} style={{ background: services.length ? `conic-gradient(var(--ops-accent) 0% ${availabilityPct}%, var(--ops-border) ${availabilityPct}% 100%)` : "var(--ops-border)" }}>
              <div><span className="text-2xl font-semibold tabular-nums">{services.length ? availabilityPct + "%" : "—"}</span><span className="text-xs text-[var(--ops-text-muted)]">Healthy</span></div>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs">
            <div className="ops-elevated p-2.5"><span className="text-[var(--ops-text-muted)]">Healthy</span><p className="font-semibold text-lg tabular-nums">{healthyServices}</p></div>
            <div className="ops-elevated p-2.5"><span className="text-[var(--ops-text-muted)]">Other status</span><p className="font-semibold text-lg tabular-nums">{services.length - healthyServices}</p></div>
          </div>
          <Link to="/services" className="ops-btn-secondary w-full text-xs">View services →</Link>
        </section>
      </div>


      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <ChartCard
          title="API Request Throughput"
          subtitle="Observed request volume from telemetry"
          right={<span className="text-[11px] font-mono text-[#94A3B8]">req/s</span>}
        >
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={timeSeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#263449" />
                <XAxis dataKey="time" tick={{ fontSize: 10, fill: "#94A3B8" }} />
                <YAxis tick={{ fontSize: 10, fill: "#94A3B8" }} />
                <Tooltip contentStyle={{ backgroundColor: "#111C2E", borderColor: "#263449", fontSize: 12 }} />
                <Area type="monotone" dataKey="throughput" stroke="#54DED1" fill="#54DED1" fillOpacity={0.18} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard
          title="Response Latency"
          subtitle="Observed API response latency"
          right={<span className="text-[11px] font-mono text-[#94A3B8]">ms</span>}
        >
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={timeSeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#263449" />
                <XAxis dataKey="time" tick={{ fontSize: 10, fill: "#94A3B8" }} />
                <YAxis tick={{ fontSize: 10, fill: "#94A3B8" }} />
                <Tooltip contentStyle={{ backgroundColor: "#111C2E", borderColor: "#263449", fontSize: 12 }} />
                <Line type="monotone" dataKey="latency" stroke="#54DED1" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard
          title="Error Rate Trends"
          subtitle="HTTP & application error percentage"
          right={<span className="text-[11px] font-mono text-[#94A3B8]">%</span>}
        >
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={timeSeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#263449" />
                <XAxis dataKey="time" tick={{ fontSize: 10, fill: "#94A3B8" }} />
                <YAxis tick={{ fontSize: 10, fill: "#94A3B8" }} />
                <Tooltip contentStyle={{ backgroundColor: "#111C2E", borderColor: "#263449", fontSize: 12 }} />
                <Area type="monotone" dataKey="errorRate" stroke="#F87171" fill="#F87171" fillOpacity={0.18} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      {/* Row 3: Service Topology Summary & Incident Severity Distribution */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard
          title="Service Dependency Topology"
          subtitle={`${depsQuery.data?.nodes.length ?? 0} nodes • ${depsQuery.data?.edges.length ?? 0} directed edges`}
          right={
            <Link to="/dependencies" className="text-xs font-medium text-[#38BDF8] hover:underline">
              Open Interactive Graph →
            </Link>
          }
        >
          {depsQuery.data && depsQuery.data.nodes.length > 0 ? (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
              {depsQuery.data.nodes.slice(0, 6).map((node) => (
                <div
                  key={node}
                  className="ops-elevated p-3 flex items-center justify-between gap-2"
                >
                  <span className="text-xs font-medium truncate">{node}</span>
                  <StatusPill label="connected" tone="info" />
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#94A3B8] py-8 text-center">
              No dependency edges recorded yet. Generate demo traffic or register edges in Service Topology.
            </p>
          )}
        </ChartCard>

        <ChartCard
          title="Incident Severity Distribution"
          subtitle="Breakdown across P1–P4 operational incidents"
        >
          <div className="h-44">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={severityDistribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#263449" />
                <XAxis dataKey="severity" tick={{ fontSize: 11, fill: "#94A3B8" }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#94A3B8" }} />
                <Tooltip contentStyle={{ backgroundColor: "#111C2E", borderColor: "#263449", fontSize: 12 }} />
                <Bar dataKey="count" fill="#54DED1" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      {/* Row 4: Active Incidents Table & Recent Deployments */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard
          title="Active Incidents"
          subtitle="Latest unresolved incidents requiring triage"
          right={<Link to="/incidents" className="text-xs text-[#38BDF8] hover:underline">Manage all →</Link>}
        >
          {activeIncidents.length === 0 ? (
            <p className="text-xs text-[#94A3B8] py-6 text-center">No active incidents.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-[#263449] text-left text-[#94A3B8]">
                    <th className="pb-2 font-medium">Title</th>
                    <th className="pb-2 font-medium">Severity</th>
                    <th className="pb-2 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#263449]">
                  {activeIncidents.slice(0, 5).map((inc) => (
                    <tr key={inc.id}>
                      <td className="py-2.5 pr-2 font-medium">{inc.title}</td>
                      <td className="py-2.5 pr-2"><StatusPill label={inc.severity} /></td>
                      <td className="py-2.5"><StatusPill label={inc.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </ChartCard>

        <ChartCard
          title="Recent Deployment History"
          subtitle="Release pipeline status & risk scores"
          right={<Link to="/deployments" className="text-xs text-[#38BDF8] hover:underline">View releases →</Link>}
        >
          {deployments.length === 0 ? (
            <p className="text-xs text-[#94A3B8] py-6 text-center">No deployments recorded yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-[#263449] text-left text-[#94A3B8]">
                    <th className="pb-2 font-medium">Release</th>
                    <th className="pb-2 font-medium">Env</th>
                    <th className="pb-2 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#263449]">
                  {deployments.slice(0, 5).map((dep) => (
                    <tr key={dep.id}>
                      <td className="py-2.5 pr-2 font-mono">{dep.release_version || dep.commit_sha.slice(0, 7)}</td>
                      <td className="py-2.5 pr-2 capitalize">{dep.environment}</td>
                      <td className="py-2.5"><StatusPill label={dep.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </ChartCard>
      </div>

      {/* Row 5: FinOps, SLO Compliance, Recovery Activity & Security Summary */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          label="Cloud Cost Overview"
          value={`$${totalCostDollars.toFixed(2)}`}
          subtext={`${finopsResources.length} tracked cloud resources`}
          icon={<Cloud className="h-4 w-4" />}
          tone="info"
          simulated={true}
        />
        <MetricCard
          label="SLO Compliance"
          value={slos.length}
          subtext={`${slos.filter((s) => s.status === "compliant").length} compliant objectives`}
          icon={<Gauge className="h-4 w-4" />}
          tone="success"
        />
        <MetricCard
          label="Recovery Activity"
          value={remediations.length}
          subtext="Allowlisted & human-approved requests"
          icon={<Wrench className="h-4 w-4" />}
          tone="accent"
        />
        <MetricCard
          label="Release Deployments"
          value={deployments.length}
          subtext="Tracked GitHub & local canary releases"
          icon={<Rocket className="h-4 w-4" />}
          tone="info"
        />
      </div>
    </div>
  );
}
