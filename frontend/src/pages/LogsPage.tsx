import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { LogEntry } from "../types/api";

export function LogsPage() {
  const { activeOrg } = useAuth();
  const [search, setSearch] = useState("");
  const [level, setLevel] = useState("");
  const [traceId, setTraceId] = useState("");
  const [deduplicate, setDeduplicate] = useState(false);

  const logsQuery = useQuery({
    queryKey: ["logs", activeOrg?.id, search, level, traceId, deduplicate],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "100" });
      if (search.trim()) params.set("search", search.trim());
      if (level) params.set("level", level);
      if (traceId.trim()) params.set("trace_id", traceId.trim());
      if (deduplicate) params.set("deduplicate", "true");
      return apiRequest<LogEntry[]>(
        `/organizations/${activeOrg!.id}/observability/logs?${params.toString()}`
      );
    },
    enabled: Boolean(activeOrg),
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Centralized Logs Explorer</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Search redacted logs across services with trace correlation and fingerprint deduplication.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search log message..."
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
          />
        </div>
        <select
          value={level}
          onChange={(e) => setLevel(e.target.value)}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="">All Levels</option>
          <option value="DEBUG">DEBUG</option>
          <option value="INFO">INFO</option>
          <option value="WARNING">WARNING</option>
          <option value="ERROR">ERROR</option>
          <option value="CRITICAL">CRITICAL</option>
        </select>
        <input
          type="text"
          value={traceId}
          onChange={(e) => setTraceId(e.target.value)}
          placeholder="Filter by trace_id"
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <label className="inline-flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={deduplicate}
            onChange={(e) => setDeduplicate(e.target.checked)}
          />
          Deduplicate
        </label>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-2">
        {(logsQuery.data ?? []).length === 0 ? (
          <p className="text-sm text-slate-500">No logs match your filters.</p>
        ) : (
          (logsQuery.data ?? []).map((log) => (
            <div
              key={log.id}
              className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 font-mono text-xs space-y-1"
            >
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-slate-400">
                  {new Date(log.created_at).toLocaleTimeString()}
                </span>
                <LevelBadge level={log.level} />
                <span className="font-semibold text-indigo-400">{log.service_name}</span>
                {log.trace_id && (
                  <button
                    type="button"
                    onClick={() => setTraceId(log.trace_id ?? "")}
                    className="text-sky-400 hover:underline"
                  >
                    trace:{log.trace_id.slice(0, 12)}
                  </button>
                )}
              </div>
              <div className="text-slate-800 dark:text-slate-200 break-all">{log.message}</div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

function LevelBadge({ level }: { level: string }) {
  const colors: Record<string, string> = {
    CRITICAL: "bg-red-500/20 text-red-400",
    ERROR: "bg-red-500/15 text-red-400",
    WARNING: "bg-amber-500/15 text-amber-400",
    INFO: "bg-emerald-500/15 text-emerald-400",
    DEBUG: "bg-slate-500/15 text-slate-400",
  };
  return (
    <span className={`px-2 py-0.5 rounded font-semibold ${colors[level] ?? colors.INFO}`}>
      {level}
    </span>
  );
}
