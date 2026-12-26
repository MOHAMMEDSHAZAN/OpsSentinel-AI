import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { UserPlus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiRequest } from "../lib/api";
import type { OrganizationMember, RoleInfo } from "../types/api";

export function MembersPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [email, setEmail] = useState("");
  const [roleName, setRoleName] = useState("sre");
  const [error, setError] = useState<string | null>(null);

  const rolesQuery = useQuery({
    queryKey: ["roles"],
    queryFn: () => apiRequest<RoleInfo[]>("/organizations/roles"),
  });

  const membersQuery = useQuery({
    queryKey: ["members", activeOrg?.id],
    queryFn: () =>
      apiRequest<OrganizationMember[]>(
        `/organizations/${activeOrg!.id}/members`
      ),
    enabled: Boolean(activeOrg),
  });

  const addMemberMutation = useMutation({
    mutationFn: () =>
      apiRequest<OrganizationMember>(
        `/organizations/${activeOrg!.id}/members`,
        {
          method: "POST",
          body: JSON.stringify({ email, role_name: roleName }),
        }
      ),
    onSuccess: () => {
      setEmail("");
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["members", activeOrg?.id] });
    },
    onError: (err) => {
      setError(
        err instanceof ApiError ? err.message : "Failed to add member."
      );
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const roles = rolesQuery.data ?? [];

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    addMemberMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Users & Enterprise RBAC</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Manage organization membership across the 10 backend-enforced RBAC
          roles.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-4"
      >
        <h2 className="text-base font-semibold flex items-center gap-2">
          <UserPlus className="w-4 h-4 text-indigo-500" />
          Add Registered User to {activeOrg.name}
        </h2>
        {error && (
          <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-500 text-sm">
            {error}
          </div>
        )}
        <div className="flex flex-wrap gap-3">
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Registered user email"
            className="flex-1 min-w-[220px] rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <select
            value={roleName}
            onChange={(e) => setRoleName(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            {roles
              .filter((r) => r.name !== "super_admin")
              .map((r) => (
                <option key={r.name} value={r.name}>
                  {r.name}
                </option>
              ))}
          </select>
          <button
            type="submit"
            disabled={addMemberMutation.isPending}
            className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
          >
            Add Member
          </button>
        </div>
      </form>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
        <h2 className="text-base font-semibold mb-4">Organization Members</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="border-b border-slate-200 dark:border-slate-800 text-xs uppercase text-slate-500">
              <tr>
                <th className="py-2.5 pr-4">Name</th>
                <th className="py-2.5 pr-4">Email</th>
                <th className="py-2.5 pr-4">Role</th>
                <th className="py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {(membersQuery.data ?? []).map((m) => (
                <tr key={m.id}>
                  <td className="py-3 pr-4 font-medium">{m.user_full_name}</td>
                  <td className="py-3 pr-4">{m.user_email}</td>
                  <td className="py-3 pr-4 font-mono text-xs">{m.role_name}</td>
                  <td className="py-3">
                    {m.is_active ? "Active" : "Inactive"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
