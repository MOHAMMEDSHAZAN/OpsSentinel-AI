import { useQuery } from "@tanstack/react-query";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiRequest } from "../lib/api";
import type { AuditLog } from "../types/api";

export function AuditLogsPage() {
  const { activeOrg } = useAuth();

  const auditQuery = useQuery({
    queryKey: ["audit-logs", activeOrg?.id],
    queryFn: () =>
      apiRequest<AuditLog[]>(
        `/organizations/${activeOrg!.id}/audit-logs?limit=100`
      ),
    enabled: Boolean(activeOrg),
    retry: false,
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Audit Logs</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Immutable security and operational audit trail for {activeOrg.name}.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
        {auditQuery.isError ? (
          <div className="p-4 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-500 text-sm">
            {auditQuery.error instanceof ApiError
              ? auditQuery.error.message
              : "You do not have permission to view audit logs."}
          </div>
        ) : (auditQuery.data ?? []).length === 0 ? (
          <p className="text-sm text-slate-500 dark:text-slate-400">
            No audit logs recorded yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="border-b border-slate-200 dark:border-slate-800 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2.5 pr-4">Timestamp</th>
                  <th className="py-2.5 pr-4">Action</th>
                  <th className="py-2.5 pr-4">Resource</th>
                  <th className="py-2.5">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {(auditQuery.data ?? []).map((log) => (
                  <tr key={log.id}>
                    <td className="py-3 pr-4 text-xs text-slate-500">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="py-3 pr-4 font-mono text-xs">{log.action}</td>
                    <td className="py-3 pr-4">{log.resource_type}</td>
                    <td className="py-3">{log.details}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
