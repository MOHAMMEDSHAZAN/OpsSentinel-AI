import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { GitBranch, Plus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type {
  ConnectedRepository,
  GitHubIntegration,
  WorkflowRun,
} from "../types/api";

export function GitHubPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [accountLogin, setAccountLogin] = useState("MOHAMMEDSHAZAN");
  const [webhookSecret, setWebhookSecret] = useState("local-demo-webhook-secret");
  const [repoName, setRepoName] = useState("MOHAMMEDSHAZAN/OpsSentinel-AI");
  const [selectedIntegrationId, setSelectedIntegrationId] = useState("");

  const integQuery = useQuery({
    queryKey: ["gh-integrations", activeOrg?.id],
    queryFn: () =>
      apiRequest<GitHubIntegration[]>(
        `/organizations/${activeOrg!.id}/delivery/github/integrations`
      ),
    enabled: Boolean(activeOrg),
  });

  const reposQuery = useQuery({
    queryKey: ["gh-repos", activeOrg?.id],
    queryFn: () =>
      apiRequest<ConnectedRepository[]>(
        `/organizations/${activeOrg!.id}/delivery/github/repositories`
      ),
    enabled: Boolean(activeOrg),
  });

  const workflowsQuery = useQuery({
    queryKey: ["gh-workflows", activeOrg?.id],
    queryFn: () =>
      apiRequest<WorkflowRun[]>(
        `/organizations/${activeOrg!.id}/delivery/workflows`
      ),
    enabled: Boolean(activeOrg),
  });

  const createIntegMutation = useMutation({
    mutationFn: () =>
      apiRequest<GitHubIntegration>(
        `/organizations/${activeOrg!.id}/delivery/github/integrations`,
        {
          method: "POST",
          body: JSON.stringify({
            installation_name: `${accountLogin} GitHub`,
            account_login: accountLogin,
            auth_mode: "local_demo",
            webhook_secret: webhookSecret,
          }),
        }
      ),
    onSuccess: (res) => {
      setSelectedIntegrationId(res.id);
      void queryClient.invalidateQueries({ queryKey: ["gh-integrations", activeOrg?.id] });
    },
  });

  const connectRepoMutation = useMutation({
    mutationFn: () =>
      apiRequest<ConnectedRepository>(
        `/organizations/${activeOrg!.id}/delivery/github/repositories`,
        {
          method: "POST",
          body: JSON.stringify({
            integration_id: selectedIntegrationId || (integQuery.data?.[0]?.id ?? ""),
            full_name: repoName,
            default_branch: "main",
          }),
        }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["gh-repos", activeOrg?.id] });
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const handleConnectInteg = (e: FormEvent) => {
    e.preventDefault();
    createIntegMutation.mutate();
  };

  const handleConnectRepo = (e: FormEvent) => {
    e.preventDefault();
    connectRepoMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">GitHub Integrations & CI/CD Monitor</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Authorize repositories, manage HMAC-SHA256 webhook connections, and inspect CI workflow runs.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <form
          onSubmit={handleConnectInteg}
          className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3"
        >
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Plus className="w-4 h-4 text-indigo-500" />
            Create GitHub Integration
          </h2>
          <input
            type="text"
            required
            value={accountLogin}
            onChange={(e) => setAccountLogin(e.target.value)}
            placeholder="GitHub username / org"
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <input
            type="password"
            required
            minLength={8}
            value={webhookSecret}
            onChange={(e) => setWebhookSecret(e.target.value)}
            placeholder="Webhook HMAC secret"
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <button
            type="submit"
            className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
          >
            Connect GitHub Account
          </button>
        </form>

        <form
          onSubmit={handleConnectRepo}
          className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3"
        >
          <h2 className="text-base font-semibold flex items-center gap-2">
            <GitBranch className="w-4 h-4 text-indigo-500" />
            Authorize Repository
          </h2>
          <select
            value={selectedIntegrationId || (integQuery.data?.[0]?.id ?? "")}
            onChange={(e) => setSelectedIntegrationId(e.target.value)}
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            {(integQuery.data ?? []).map((i) => (
              <option key={i.id} value={i.id}>
                {i.installation_name} ({i.auth_mode})
              </option>
            ))}
          </select>
          <input
            type="text"
            required
            value={repoName}
            onChange={(e) => setRepoName(e.target.value)}
            placeholder="owner/repo"
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={(integQuery.data ?? []).length === 0}
            className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-medium"
          >
            Connect Repository
          </button>
        </form>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-3">
        <h2 className="text-base font-semibold">
          Connected Repositories ({(reposQuery.data ?? []).length}) & CI Workflow Runs (
          {(workflowsQuery.data ?? []).length})
        </h2>
        {(workflowsQuery.data ?? []).length === 0 ? (
          <p className="text-sm text-slate-500">No workflow runs recorded yet.</p>
        ) : (
          <div className="space-y-2">
            {(workflowsQuery.data ?? []).map((w) => (
              <div
                key={w.id}
                className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 flex justify-between text-xs"
              >
                <span>
                  <strong>{w.workflow_name}</strong> ({w.branch} • {w.commit_sha.slice(0, 7)})
                </span>
                <span className={w.conclusion === "success" ? "text-emerald-400" : "text-red-400"}>
                  {w.conclusion ?? w.status} ({w.source})
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
