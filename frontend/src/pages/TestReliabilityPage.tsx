import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, CheckSquare, Upload } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { FlakyTestItem, TestRunItem } from "../types/api";

const SAMPLE_JUNIT = `<testsuite name="api-tests" tests="2" failures="0">
  <testcase classname="auth" name="test_login_ok" time="0.12"/>
  <testcase classname="orders" name="test_checkout_ok" time="0.24"/>
</testsuite>`;

export function TestReliabilityPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [suiteName, setSuiteName] = useState("ci-unit");
  const [xmlPayload, setXmlPayload] = useState(SAMPLE_JUNIT);

  const runsQuery = useQuery({
    queryKey: ["test-runs", activeOrg?.id],
    queryFn: () =>
      apiRequest<TestRunItem[]>(
        `/organizations/${activeOrg!.id}/devsecops/tests/runs`
      ),
    enabled: Boolean(activeOrg),
  });

  const flakyQuery = useQuery({
    queryKey: ["flaky-tests", activeOrg?.id],
    queryFn: () =>
      apiRequest<FlakyTestItem[]>(
        `/organizations/${activeOrg!.id}/devsecops/tests/flaky`
      ),
    enabled: Boolean(activeOrg),
  });

  const ingestMutation = useMutation({
    mutationFn: () =>
      apiRequest<TestRunItem>(
        `/organizations/${activeOrg!.id}/devsecops/tests/junit`,
        {
          method: "POST",
          body: JSON.stringify({
            suite_name: suiteName,
            xml_payload: xmlPayload,
          }),
        }
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["test-runs", activeOrg?.id] });
      void queryClient.invalidateQueries({ queryKey: ["flaky-tests", activeOrg?.id] });
    },
  });

  if (!activeOrg) {
    return <p className="text-sm text-slate-500">Select an organization first.</p>;
  }

  const handleIngest = (e: FormEvent) => {
    e.preventDefault();
    ingestMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Test Reliability & Flaky Test Detection</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          XXE-safe JUnit XML ingestion, reliability scoring, and alternation-based flaky test detection.
        </p>
      </div>

      <form
        onSubmit={handleIngest}
        className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3"
      >
        <h2 className="text-base font-semibold flex items-center gap-2">
          <Upload className="w-4 h-4 text-indigo-500" />
          Ingest JUnit XML Report
        </h2>
        <input
          type="text"
          value={suiteName}
          onChange={(e) => setSuiteName(e.target.value)}
          placeholder="Suite name"
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
        />
        <textarea
          rows={4}
          value={xmlPayload}
          onChange={(e) => setXmlPayload(e.target.value)}
          className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 font-mono text-xs"
        />
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
        >
          Ingest Report
        </button>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-3">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-amber-500" />
            Detected Flaky Tests ({(flakyQuery.data ?? []).length})
          </h2>
          {(flakyQuery.data ?? []).length === 0 ? (
            <p className="text-sm text-slate-500">No flaky tests detected across runs.</p>
          ) : (
            (flakyQuery.data ?? []).map((f) => (
              <div key={f.test_identifier} className="p-3 rounded-lg border border-amber-500/30 bg-amber-500/10 text-xs">
                <div className="font-semibold">{f.test_identifier}</div>
                <div>
                  Reliability: {(f.reliability_score * 100).toFixed(1)}% • Transitions: {f.transitions} (
                  {f.passes}P / {f.failures}F)
                </div>
              </div>
            ))
          )}
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-3">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <CheckSquare className="w-4 h-4 text-indigo-500" />
            Recent Test Runs ({(runsQuery.data ?? []).length})
          </h2>
          {(runsQuery.data ?? []).map((r) => (
            <div key={r.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 text-xs flex justify-between">
              <span>
                <strong>{r.suite_name}</strong> ({r.total_tests} tests)
              </span>
              <span>
                {r.passed_tests} passed / {r.failed_tests} failed
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
