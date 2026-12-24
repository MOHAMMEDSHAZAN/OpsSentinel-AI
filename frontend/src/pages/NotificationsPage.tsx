import { useQuery } from "@tanstack/react-query";
import { BellRing } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { NotificationItem } from "../types/api";

export function NotificationsPage() {
  const { activeOrg } = useAuth();

  const notifQuery = useQuery({
    queryKey: ["notifications", activeOrg?.id],
    queryFn: () =>
      apiRequest<NotificationItem[]>(
        `/organizations/${activeOrg!.id}/enterprise/notifications`
      ),
    enabled: Boolean(activeOrg),
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Enterprise Notification Center</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Deduplicated operational notifications with SSRF-protected webhook channels.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-3">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <BellRing className="w-4 h-4 text-indigo-500" />
          Notifications ({(notifQuery.data ?? []).length})
        </h2>
        {(notifQuery.data ?? []).length === 0 ? (
          <p className="text-sm text-slate-500">No notifications recorded yet.</p>
        ) : (
          (notifQuery.data ?? []).map((n) => (
            <div key={n.id} className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800 text-xs">
              <div className="font-semibold text-sm">
                [{n.severity}] {n.title} (x{n.occurrence_count})
              </div>
              <div className="text-slate-400 mt-1">{n.message}</div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
