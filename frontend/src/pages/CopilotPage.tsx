import { FormEvent, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Bot, CheckCircle2, FileText, Lock, Send, Sparkles } from "lucide-react";
import { ChartCard, OrgRequiredBanner, PageHeader, StatusPill } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { CopilotResponse, Incident, ServiceItem } from "../types/api";

const SUGGESTED_QUESTIONS = [
  "Summarize active incidents and their suspected root causes.",
  "Which services are currently degraded or violating SLOs?",
  "What FinOps rightsizing savings are available?",
  "List unresolved critical or high security findings.",
];

export function CopilotPage() {
  const { activeOrg } = useAuth();
  const [question, setQuestion] = useState("");
  const [history, setHistory] = useState<Array<{ q: string; res: CopilotResponse }>>([]);

  const incidentsQuery = useQuery({
    queryKey: ["copilot-incidents", activeOrg?.id],
    queryFn: () => apiRequest<Incident[]>(`/organizations/${activeOrg!.id}/reliability/incidents`),
    enabled: Boolean(activeOrg),
  });

  const servicesQuery = useQuery({
    queryKey: ["copilot-services", activeOrg?.id],
    queryFn: () => apiRequest<ServiceItem[]>(`/organizations/${activeOrg!.id}/services`),
    enabled: Boolean(activeOrg),
  });

  const askMutation = useMutation({
    mutationFn: (q: string) =>
      apiRequest<CopilotResponse>(`/organizations/${activeOrg!.id}/enterprise/assistant/ask`, {
        method: "POST",
        body: JSON.stringify({ question: q }),
      }),
    onSuccess: (res, q) => {
      setHistory((prev) => [...prev, { q, res }]);
      setQuestion("");
    },
  });

  if (!activeOrg) {
    return <OrgRequiredBanner />;
  }

  const latest = history[history.length - 1]?.res;
  const activeIncidents = (incidentsQuery.data ?? []).filter(
    (i) => !["resolved", "closed"].includes(i.status.toLowerCase())
  );
  const services = servicesQuery.data ?? [];

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (question.trim().length >= 2) {
      askMutation.mutate(question.trim());
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Operations Copilot"
        subtitle="Tenant-scoped, evidence-grounded operational assistant with strict read-only execution boundaries"
        badge={
          <div className="flex items-center gap-2">
            <StatusPill label="Deterministic Grounded Mode" tone="info" />
            <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-xs font-medium text-[#34D399]">
              <Lock className="w-3 h-3" /> Read-Only
            </span>
          </div>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <ChartCard
          className="lg:col-span-8 flex flex-col"
          title="Investigation Workspace"
          subtitle="Every answer cites exact database records ([E1], [E2], ...) from your organization"
        >
          <div className="flex flex-wrap gap-2 mb-4">
            {SUGGESTED_QUESTIONS.map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => askMutation.mutate(q)}
                disabled={askMutation.isPending}
                className="ops-btn-secondary py-1.5 px-2.5 text-xs text-left"
              >
                <Sparkles className="w-3 h-3 text-[#38BDF8] shrink-0" />
                <span>{q}</span>
              </button>
            ))}
          </div>

          <div className="space-y-3 min-h-[280px] max-h-[420px] overflow-y-auto pr-1 mb-4">
            {history.length === 0 ? (
              <div className="ops-elevated p-6 text-center text-xs text-[#94A3B8]">
                <Bot className="w-7 h-7 text-[#38BDF8] mx-auto mb-2" />
                Ask an operational question or click a suggested prompt above to query live incidents, SLOs, security findings, and FinOps telemetry.
              </div>
            ) : (
              history.map((item, idx) => (
                <div key={idx} className="space-y-2">
                  <div className="ml-auto max-w-[85%] rounded-xl bg-[#38BDF8]/15 border border-[#38BDF8]/30 px-3.5 py-2.5 text-xs text-[#F8FAFC]">
                    {item.q}
                  </div>
                  <div className="ops-elevated p-3.5 space-y-2 text-xs">
                    <div className="flex items-center justify-between text-[11px] text-[#94A3B8]">
                      <span className="flex items-center gap-1.5 font-medium text-[#38BDF8]">
                        <Bot className="w-3.5 h-3.5" /> OpsSentinel Copilot ({item.res.provider})
                      </span>
                      <span>{item.res.evidence.length} citations</span>
                    </div>
                    <p className="whitespace-pre-wrap text-[#CBD5E1] leading-relaxed">
                      {item.res.answer}
                    </p>
                  </div>
                </div>
              ))
            )}
          </div>

          <form onSubmit={handleSubmit} className="flex gap-2">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask about active incidents, root causes, SLO burn rate, or FinOps..."
              className="ops-input flex-1 text-xs"
            />
            <button
              type="submit"
              disabled={askMutation.isPending || question.trim().length < 2}
              className="ops-btn-primary text-xs"
            >
              <Send className="w-3.5 h-3.5" />
              {askMutation.isPending ? "Querying..." : "Ask"}
            </button>
          </form>
        </ChartCard>

        <div className="lg:col-span-4 space-y-4">
          <ChartCard title="Evidence Citations" subtitle="Records backing the latest response">
            {latest && latest.evidence.length > 0 ? (
              <div className="space-y-2 text-xs">
                {latest.evidence.map((ev, idx) => (
                  <div key={idx} className="ops-elevated p-2.5 space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-[11px] text-[#38BDF8]">
                        [E{idx + 1}] {ev.type}
                      </span>
                      <CheckCircle2 className="w-3.5 h-3.5 text-[#34D399]" />
                    </div>
                    <div className="font-mono text-[10px] text-[#94A3B8] truncate">ID: {ev.id}</div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-[#94A3B8]">
                Supporting database evidence IDs will appear here after your first query.
              </p>
            )}
          </ChartCard>

          <ChartCard title="Live Workspace Context" subtitle="Scoped to current organization">
            <div className="space-y-2 text-xs">
              <div className="ops-elevated p-2.5 flex items-center justify-between">
                <span className="text-[#94A3B8]">Active Incidents</span>
                <span className="font-semibold tabular-nums">{activeIncidents.length}</span>
              </div>
              <div className="ops-elevated p-2.5 flex items-center justify-between">
                <span className="text-[#94A3B8]">Registered Services</span>
                <span className="font-semibold tabular-nums">{services.length}</span>
              </div>
              <div className="ops-elevated p-2.5 flex items-center gap-2 text-[11px] text-[#94A3B8]">
                <FileText className="w-3.5 h-3.5 text-[#38BDF8] shrink-0" />
                <span>External LLM providers are disabled unless configured via env; deterministic fallback is active.</span>
              </div>
            </div>
          </ChartCard>
        </div>
      </div>
    </div>
  );
}
