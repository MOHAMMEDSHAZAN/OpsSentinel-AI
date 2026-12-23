import { useQuery } from "@tanstack/react-query";
import { Activity, AlertTriangle, CheckCircle2, ClipboardList, Server } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { AuditLog, MonitoringTarget, ServiceItem } from "../types/api";

export function DashboardPage() {
  const { activeOrg } = useAuth();

  const servicesQuery = useQuery({
    queryKey: ["services", activeOrg?.id],
    queryFn: () =>
      apiRequest<ServiceItem[]>(`/organizations/${activeOrg!.id}/services`),
    enabled: Boolean(activeOrg),
  });

  const targetsQuery = useQuery({
    queryKey: ["targets", activeOrg?.id],
    queryFn: () =>
      apiRequest<MonitoringTarget[]>(
        `/organizations/${activeOrg!.id}/monitoring-targets`
      ),
    enabled: Boolean(activeOrg),
  });

  const auditQuery = useQuery({
    queryKey: ["audit", activeOrg?.id],
    queryFn: () =>
      apiRequest<AuditLog[]>(
        `/organizations/${activeOrg!.id}/audit-logs?limit=5`
      ),
    enabled: Boolean(activeOrg),
    retry: false,
  });

  if (!activeOrg) {
    return (
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-8 text-center">
        <h2 className="text-lg font-semibold mb-2">No Organization Selected</h2>
        <p className="text-sm text-slate-500 dark:text-slate-400 mb-4">
          Create or select an organization to view reliability metrics.
        </p>
        <Link
          to="/organizations"
          className="inline-block px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium"
        >
          Go to Organizations
        </Link>
      </div>
    );
  }

  const services = servicesQuery.data ?? [];
  const targets = targetsQuery.data ?? [];
  const healthyCount = services.filter((s) => s.status === "healthy").length;
  const unhealthyCount = services.filter((s) => s.status === "unhealthy" || s.status === "degraded").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">{activeOrg.name} — Overview</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Role: <span className="font-medium">{activeOrg.my_role}</span> •
            Real-time service and probe telemetry
          </p>
        </div>
        <Link
          to="/services"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
        >
          Register Service
        </Link>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Registered Services"
          value={services.length}
          icon={<Server className="w-5 h-5 text-indigo-500" />}
        />
        <StatCard
          label="Healthy Services"
          value={healthyCount}
          icon={<CheckCircle2 className="w-5 h-5 text-emerald-500" />}
        />
        <StatCard
          label="Degraded / Unhealthy"
          value={unhealthyCount}
          icon={<AlertTriangle className="w-5 h-5 text-amber-500" />}
        />
        <StatCard
          label="Monitoring Targets"
          value={targets.length}
          icon={<Activity className="w-5 h-5 text-sky-500" />}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
          <h2 className="text-base font-semibold mb-4">Service Health</h2>
          {services.length === 0 ? (
            <p className="text-sm text-slate-500 dark:text-slate-400">
              No services registered yet.
            </p>
          ) : (
            <div className="space-y-3">
              {services.slice(0, 6).map((svc) => (
                <div
                  key={svc.id}
                  className="flex items-center justify-between p-3 rounded-lg border border-slate-200 dark:border-slate-800"
                >
                  <div>
                    <div className="font-medium text-sm">{svc.name}</div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">
                      {svc.service_type} • {svc.environment}
                    </div>
                  </div>
                  <StatusBadge status={svc.status} />
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
          <h2 className="text-base font-semibold mb-4 flex items-center gap-2">
            <ClipboardList className="w-4 h-4 text-indigo-500" />
            Recent Audit Activity
          </h2>
          {auditQuery.isError ? (
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Audit log access requires an authorized role (e.g. org_admin, sre,
              security_engineer, read_only_auditor).
            </p>
          ) : (auditQuery.data ?? []).length === 0 ? (
            <p className="text-sm text-slate-500 dark:text-slate-400">
              No audit events recorded yet.
            </p>
          ) : (
            <div className="space-y-3">
              {(auditQuery.data ?? []).map((log) => (
                <div
                  key={log.id}
                  className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 text-sm"
                >
                  <div className="font-medium">{log.action}</div>
                  <div className="text-xs text-slate-500 dark:text-slate-400">
                    {log.details || log.resource_type} •{" "}
                    {new Date(log.created_at).toLocaleString()}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function StatCard({
  label,
  value,
  icon,
}: {
  label: string;
  value: number;
  icon: React.ReactNode;
}) {
  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 flex items-center justify-between">
      <div>
        <div className="text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
          {label}
        </div>
        <div className="text-2xl font-bold mt-1">{value}</div>
      </div>
      <div className="p-2.5 rounded-lg bg-slate-100 dark:bg-slate-800">
        {icon}
      </div>
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    healthy: "bg-emerald-500/15 text-emerald-500 border-emerald-500/30",
    degraded: "bg-amber-500/15 text-amber-500 border-amber-500/30",
    unhealthy: "bg-red-500/15 text-red-500 border-red-500/30",
    unknown: "bg-slate-500/15 text-slate-400 border-slate-500/30",
  };
  return (
    <span
      className={`px-2.5 py-0.5 rounded-full text-xs font-medium border ${
        styles[status] ?? styles.unknown
      }`}
    >
      {status}
    </span>
  );
}
