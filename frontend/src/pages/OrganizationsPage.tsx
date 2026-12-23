import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Building2, CheckCircle2, Plus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiRequest } from "../lib/api";
import type { Organization } from "../types/api";

export function OrganizationsPage() {
  const { organizations, activeOrg, selectOrganization, refreshOrganizations } =
    useAuth();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setCreating(true);
    try {
      const created = await apiRequest<Organization>("/organizations", {
        method: "POST",
        body: JSON.stringify({ name, slug, description }),
      });
      await refreshOrganizations();
      selectOrganization(created.id);
      setName("");
      setSlug("");
      setDescription("");
      navigate("/dashboard");
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to create organization."
      );
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Organizations</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Select an active tenant workspace or create a new organization.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
          <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
            <Building2 className="w-5 h-5 text-indigo-500" />
            Your Organizations
          </h2>
          {organizations.length === 0 ? (
            <p className="text-sm text-slate-500 dark:text-slate-400">
              You do not belong to any organizations yet. Create one to begin.
            </p>
          ) : (
            <div className="space-y-3">
              {organizations.map((org) => {
                const isSelected = activeOrg?.id === org.id;
                return (
                  <button
                    key={org.id}
                    type="button"
                    onClick={() => {
                      selectOrganization(org.id);
                      navigate("/dashboard");
                    }}
                    className={`w-full text-left p-4 rounded-xl border transition-colors flex items-center justify-between ${
                      isSelected
                        ? "border-indigo-500 bg-indigo-500/10"
                        : "border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/60"
                    }`}
                  >
                    <div>
                      <div className="font-semibold">{org.name}</div>
                      <div className="text-xs text-slate-500 dark:text-slate-400">
                        slug: {org.slug} • role: {org.my_role ?? "member"}
                      </div>
                    </div>
                    {isSelected && (
                      <CheckCircle2 className="w-5 h-5 text-indigo-500" />
                    )}
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
          <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
            <Plus className="w-5 h-5 text-indigo-500" />
            Create New Organization
          </h2>
          {error && (
            <div className="mb-4 p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-500 text-sm">
              {error}
            </div>
          )}
          <form onSubmit={handleCreate} className="space-y-4">
            <div>
              <label className="block text-sm font-medium mb-1">
                Organization Name
              </label>
              <input
                type="text"
                required
                minLength={2}
                value={name}
                onChange={(e) => {
                  const val = e.target.value;
                  setName(val);
                  setSlug(
                    val
                      .toLowerCase()
                      .replace(/[^a-z0-9]+/g, "-")
                      .replace(/^-|-$/g, "")
                  );
                }}
                placeholder="Acme Cloud Operations"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Slug</label>
              <input
                type="text"
                required
                pattern="^[a-z0-9-]+$"
                value={slug}
                onChange={(e) => setSlug(e.target.value)}
                placeholder="acme-cloud-ops"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">
                Description
              </label>
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                rows={2}
                placeholder="Production reliability workspace"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={creating}
              className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium disabled:opacity-50"
            >
              {creating ? "Creating..." : "Create Organization"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
