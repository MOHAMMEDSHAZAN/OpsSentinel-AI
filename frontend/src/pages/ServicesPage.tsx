import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pause, Play, Plus, Search, Trash2 } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiRequest } from "../lib/api";
import type { ServiceItem } from "../types/api";
import { StatusBadge } from "./DashboardPage";

export function ServicesPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [environmentFilter, setEnvironmentFilter] = useState("");
  const [name, setName] = useState("");
  const [serviceType, setServiceType] = useState("backend");
  const [environment, setEnvironment] = useState("production");
  const [ownerTeam, setOwnerTeam] = useState("platform");
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);

  const servicesQuery = useQuery({
    queryKey: ["services", activeOrg?.id, search, environmentFilter],
    queryFn: () => {
      const params = new URLSearchParams();
      if (search.trim()) params.set("search", search.trim());
      if (environmentFilter) params.set("environment", environmentFilter);
      const qs = params.toString() ? `?${params.toString()}` : "";
      return apiRequest<ServiceItem[]>(
        `/organizations/${activeOrg!.id}/services${qs}`
      );
    },
    enabled: Boolean(activeOrg),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest<ServiceItem>(`/organizations/${activeOrg!.id}/services`, {
        method: "POST",
        body: JSON.stringify({
          name,
          service_type: serviceType,
          environment,
          owner_team: ownerTeam,
          description,
        }),
      }),
    onSuccess: () => {
      setName("");
      setDescription("");
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["services", activeOrg?.id] });
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Failed to create service.");
    },
  });

  const togglePauseMutation = useMutation({
    mutationFn: (svc: ServiceItem) =>
      apiRequest<ServiceItem>(
        `/organizations/${activeOrg!.id}/services/${svc.id}`,
        {
          method: "PATCH",
          body: JSON.stringify({
            is_monitoring_paused: !svc.is_monitoring_paused,
          }),
        }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["services", activeOrg?.id] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest<void>(`/organizations/${activeOrg!.id}/services/${id}`, {
        method: "DELETE",
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["services", activeOrg?.id] });
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    createMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Application Services</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Register and manage services within {activeOrg.name}.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-4"
      >
        <h2 className="text-base font-semibold flex items-center gap-2">
          <Plus className="w-4 h-4 text-indigo-500" />
          Register Service
        </h2>
        {error && (
          <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-500 text-sm">
            {error}
          </div>
        )}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <input
            type="text"
            required
            minLength={2}
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Service name (e.g. order-api)"
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <select
            value={serviceType}
            onChange={(e) => setServiceType(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            <option value="backend">Backend</option>
            <option value="frontend">Frontend</option>
            <option value="gateway">API Gateway</option>
            <option value="database">Database</option>
            <option value="worker">Background Worker</option>
          </select>
          <select
            value={environment}
            onChange={(e) => setEnvironment(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            <option value="production">Production</option>
            <option value="staging">Staging</option>
            <option value="demo">Demo</option>
          </select>
          <input
            type="text"
            value={ownerTeam}
            onChange={(e) => setOwnerTeam(e.target.value)}
            placeholder="Owner team"
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
        </div>
        <div className="flex flex-wrap gap-3 items-center justify-between">
          <input
            type="text"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Short service description (optional)"
            className="flex-1 min-w-[240px] rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={createMutation.isPending}
            className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium disabled:opacity-50"
          >
            {createMutation.isPending ? "Saving..." : "Add Service"}
          </button>
        </div>
      </form>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-4">
        <div className="flex flex-wrap gap-3 items-center justify-between">
          <div className="relative flex-1 min-w-[220px] max-w-sm">
            <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search services..."
              className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
            />
          </div>
          <select
            value={environmentFilter}
            onChange={(e) => setEnvironmentFilter(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            <option value="">All Environments</option>
            <option value="production">Production</option>
            <option value="staging">Staging</option>
            <option value="demo">Demo</option>
          </select>
        </div>

        {(servicesQuery.data ?? []).length === 0 ? (
          <p className="text-sm text-slate-500 dark:text-slate-400">
            No services match your filter.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="border-b border-slate-200 dark:border-slate-800 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2.5 pr-4">Service</th>
                  <th className="py-2.5 pr-4">Type</th>
                  <th className="py-2.5 pr-4">Environment</th>
                  <th className="py-2.5 pr-4">Owner</th>
                  <th className="py-2.5 pr-4">Status</th>
                  <th className="py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {(servicesQuery.data ?? []).map((svc) => (
                  <tr key={svc.id}>
                    <td className="py-3 pr-4 font-medium">{svc.name}</td>
                    <td className="py-3 pr-4">{svc.service_type}</td>
                    <td className="py-3 pr-4">{svc.environment}</td>
                    <td className="py-3 pr-4">{svc.owner_team}</td>
                    <td className="py-3 pr-4">
                      <StatusBadge status={svc.status} />
                    </td>
                    <td className="py-3 text-right space-x-2">
                      <button
                        type="button"
                        onClick={() => togglePauseMutation.mutate(svc)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-300 dark:border-slate-700 text-xs hover:bg-slate-100 dark:hover:bg-slate-800"
                      >
                        {svc.is_monitoring_paused ? (
                          <>
                            <Play className="w-3 h-3" /> Resume
                          </>
                        ) : (
                          <>
                            <Pause className="w-3 h-3" /> Pause
                          </>
                        )}
                      </button>
                      <button
                        type="button"
                        onClick={() => deleteMutation.mutate(svc.id)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-red-500/30 text-red-500 text-xs hover:bg-red-500/10"
                      >
                        <Trash2 className="w-3 h-3" /> Delete
                      </button>
                    </td>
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
