import { FormEvent, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Bot, Send } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { CopilotResponse } from "../types/api";

export function CopilotPage() {
  const { activeOrg } = useAuth();
  const [question, setQuestion] = useState("");
  const [history, setHistory] = useState<Array<{ q: string; res: CopilotResponse }>>([]);

  const askMutation = useMutation({
    mutationFn: (q: string) =>
      apiRequest<CopilotResponse>(
        `/organizations/${activeOrg!.id}/enterprise/assistant/ask`,
        {
          method: "POST",
          body: JSON.stringify({ question: q }),
        }
      ),
    onSuccess: (res, q) => {
      setHistory((prev) => [...prev, { q, res }]);
      setQuestion("");
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (question.trim().length >= 2) {
      askMutation.mutate(question.trim());
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <Bot className="w-6 h-6 text-indigo-500" />
          OpsSentinel AI Copilot (Grounded & Read-Only)
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Answers grounded strictly in authorized telemetry, incidents, RCA, security findings, FinOps, and SLO records.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="flex gap-3">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about active incidents, security findings, cloud costs, or SLO budgets..."
          className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-4 py-2.5 text-sm"
        />
        <button
          type="submit"
          disabled={askMutation.isPending}
          className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
        >
          <Send className="w-4 h-4" /> Ask
        </button>
      </form>

      <div className="space-y-4">
        {history.map((item, idx) => (
          <div
            key={idx}
            className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-2"
          >
            <div className="text-sm font-semibold text-indigo-400">Q: {item.q}</div>
            <pre className="whitespace-pre-wrap text-xs font-sans text-slate-200">
              {item.res.answer}
            </pre>
            <div className="text-xs text-slate-500">
              Evidence Citations ({item.res.evidence.length}):{" "}
              {item.res.evidence.map((e) => `${e.type}:${e.id.slice(0, 8)}`).join(", ") || "None"}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
