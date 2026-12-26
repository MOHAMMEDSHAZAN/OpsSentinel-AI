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
          label="System Availability"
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

      {/* Row 2: Telemetry Time-Series */}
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
                <Area type="monotone" dataKey="throughput" stroke="#38BDF8" fill="#38BDF8" fillOpacity={0.18} />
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
                <Line type="monotone" dataKey="latency" stroke="#818CF8" strokeWidth={2} dot={false} />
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
                <Bar dataKey="count" fill="#38BDF8" radius={[4, 4, 0, 0]} />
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
