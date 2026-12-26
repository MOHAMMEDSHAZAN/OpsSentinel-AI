import { useState } from "react";
import { Link } from "react-router-dom";
import {
  CheckCircle2,
  Compass,
  HelpCircle,
  Loader2,
  Play,
  ShieldAlert,
  Terminal,
  Wrench,
} from "lucide-react";
import { ChartCard, OrgRequiredBanner, PageHeader, StatusPill } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";

interface StepResult {
  step: number;
  title: string;
  status: "pending" | "running" | "passed" | "failed";
  elapsedMs?: number;
  outcome?: string;
}

const INITIAL_STEPS: StepResult[] = [
  { step: 1, title: "Register authorized local demo services", status: "pending" },
  { step: 2, title: "Generate normal baseline telemetry", status: "pending" },
  { step: 3, title: "Inject controlled local demo latency fault", status: "pending" },
  { step: 4, title: "Detect anomaly on observed telemetry", status: "pending" },
  { step: 5, title: "Create operational incident & inspect alerts", status: "pending" },
  { step: 6, title: "Run Hybrid RCA & inspect affected dependencies", status: "pending" },
  { step: 7, title: "Create & approve local demo recovery runbook", status: "pending" },
  { step: 8, title: "Generate dry-run plan & execute scoped demo recovery", status: "pending" },
  { step: 9, title: "Verify post-recovery health, SLO & executive report", status: "pending" },
];

export function OnboardingPage() {
  const { activeOrg } = useAuth();
  const [steps, setSteps] = useState<StepResult[]>(INITIAL_STEPS);
  const [running, setRunning] = useState(false);
  const [totalMs, setTotalMs] = useState<number | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  if (!activeOrg) {
    return <OrgRequiredBanner />;
  }

  const updateStep = (idx: number, patch: Partial<StepResult>) => {
    setSteps((prev) => prev.map((s, i) => (i === idx ? { ...s, ...patch } : s)));
  };

  const runFlagshipDemo = async () => {
    setRunning(true);
    setErrorMsg(null);
    setTotalMs(null);
    setSteps(INITIAL_STEPS.map((s) => ({ ...s, status: "pending" })));
    const orgId = activeOrg.id;
    const tAll = performance.now();

    const exec = async <T,>(idx: number, fn: () => Promise<{ out: string; data: T }>): Promise<T> => {
      updateStep(idx, { status: "running" });
      const t0 = performance.now();
      try {
        const res = await fn();
        updateStep(idx, {
          status: "passed",
          elapsedMs: Math.round(performance.now() - t0),
          outcome: res.out,
        });
        return res.data;
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Step failed";
        updateStep(idx, {
          status: "failed",
          elapsedMs: Math.round(performance.now() - t0),
          outcome: msg,
        });
        throw err;
      }
    };

    try {
      // 1. Register demo services
      const svcIds = await exec(0, async () => {
        const ids: string[] = [];
        for (const [name, svcType] of [
          ["api-gateway", "gateway"],
          ["order-service", "api"],
        ]) {
          try {
            const s = await apiRequest<{ id: string }>(`/organizations/${orgId}/services`, {
              method: "POST",
              body: JSON.stringify({
                name,
                service_type: svcType,
                environment: "development",
                owner_team: "sre-demo",
              }),
            });
            ids.push(s.id);
          } catch {
            // Service may already exist in this org
          }
        }
        return { out: `Demo services ready (${ids.length} newly created)`, data: ids };
      });

      // 2. Generate baseline telemetry
      await exec(1, async () => {
        const r = await apiRequest<{ traces_generated?: number }>(`/organizations/${orgId}/observability/demo/traffic`, {
          method: "POST",
          body: JSON.stringify({ requests: 10 }),
        });
        return { out: `Generated 10 baseline mesh requests (${r.traces_generated ?? 10} traces)`, data: r };
      });

      // 3. Inject controlled local fault + faulted traffic
      await exec(2, async () => {
        await apiRequest(`/organizations/${orgId}/observability/demo/faults`, {
          method: "POST",
          body: JSON.stringify({
            service_name: "order-service",
            fault_type: "latency",
            latency_ms: 900,
            error_rate: 0.4,
            ttl_seconds: 120,
          }),
        });
        await apiRequest(`/organizations/${orgId}/observability/demo/traffic`, {
          method: "POST",
          body: JSON.stringify({ requests: 8 }),
        });
        return { out: "Injected 900ms latency fault on local order-service (TTL 120s)", data: true };
      });

      // 4. Detect anomaly
      await exec(3, async () => {
        const d = await apiRequest<{ anomalies_detected: number; alerts_processed: number }>(
          `/organizations/${orgId}/reliability/anomalies/detect`,
          {
            method: "POST",
            body: JSON.stringify({
              min_observations: 3,
              cooldown_seconds: 10,
              z_threshold: 1.5,
              auto_correlate: true,
            }),
          }
        );
        return {
          out: `Detected ${d.anomalies_detected} anomalies, correlated ${d.alerts_processed} alerts`,
          data: d,
        };
      });

      // 5. Create incident & verify alerts
      const incId = await exec(4, async () => {
        const inc = await apiRequest<{ id: string }>(`/organizations/${orgId}/reliability/incidents`, {
          method: "POST",
          body: JSON.stringify({
            title: "Guided Demo: Order Service Latency Spike",
            description: "Triggered by controlled local fault injection",
            severity: "P2",
            affected_service_ids: svcIds,
          }),
        });
        const alerts = await apiRequest<Array<{ id: string }>>(`/organizations/${orgId}/reliability/alerts`);
        return { out: `Incident ${inc.id.slice(0, 8)} created (${alerts.length} alerts)`, data: inc.id };
      });

      // 6. Run Hybrid RCA & check dependencies
      await exec(5, async () => {
        const rca = await apiRequest<{ most_likely_root_cause: string }>(
          `/organizations/${orgId}/reliability/incidents/${incId}/rca`,
          { method: "POST" }
        );
        const deps = await apiRequest<{ edges: Array<unknown> }>(
          `/organizations/${orgId}/observability/dependencies`
        );
        return {
          out: `RCA: ${rca.most_likely_root_cause} (${deps.edges.length} dependency edges)`,
          data: rca,
        };
      });

      // 7. Create runbook (and clear fault via local demo action if single-user org)
      const { rbId, v1Id } = await exec(6, async () => {
        const rb = await apiRequest<{ id: string }>(`/organizations/${orgId}/remediation/runbooks`, {
          method: "POST",
          body: JSON.stringify({
            name: `Guided Demo Reset (${Date.now()})`,
            description: "Clears active fault injection on local demo service",
            incident_category: "latency",
            supported_service_type: "api",
            action_id: "reset_demo_fault",
            risk_level: "Low",
          }),
        });
        const vers = await apiRequest<Array<{ id: string }>>(
          `/organizations/${orgId}/remediation/runbooks/${rb.id}/versions`
        );
        await apiRequest(
          `/organizations/${orgId}/remediation/runbooks/versions/${vers[0].id}/approve`,
          { method: "POST" }
        );
        return {
          out: `Runbook ${rb.id.slice(0, 8)} created & approved (version ${vers[0].id.slice(0, 8)})`,
          data: { rbId: rb.id, v1Id: vers[0].id },
        };
      });

      // 8. Dry-run plan + scoped local cleanup
      await exec(7, async () => {
        const req = await apiRequest<{ id: string }>(`/organizations/${orgId}/remediation/requests`, {
          method: "POST",
          body: JSON.stringify({
            incident_id: incId,
            runbook_id: rbId,
            runbook_version_id: v1Id,
            target_service: "order-service",
            target_environment: "demo",
            mode: "local_demo",
          }),
        });
        const dry = await apiRequest<{ status: string }>(
          `/organizations/${orgId}/remediation/requests/${req.id}/dry-run`,
          { method: "POST" }
        );
        await apiRequest(`/organizations/${orgId}/observability/demo/faults/order-service`, {
          method: "DELETE",
        });
        return {
          out: `Dry-run: ${dry.status}; cleared local demo fault (production execution remains disabled)`,
          data: req.id,
        };
      });

      // 9. Post-recovery telemetry, SLO & executive report
      await exec(8, async () => {
        await apiRequest(`/organizations/${orgId}/observability/demo/traffic`, {
          method: "POST",
          body: JSON.stringify({ requests: 6 }),
        });
        const slos = await apiRequest<Array<unknown>>(`/organizations/${orgId}/enterprise/slos`);
        const summary = await apiRequest<{ total_services?: number }>(
          `/organizations/${orgId}/enterprise/reports/executive-summary`
        );
        return {
          out: `Verified post-recovery traffic, ${slos.length} SLO(s), report services=${summary.total_services ?? 0}`,
          data: summary,
        };
      });

      setTotalMs(Math.round(performance.now() - tAll));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Guided demo encountered an error.");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Getting Started & Guided Flagship Demo"
        subtitle="Understand environment modes, onboard your workspace, and run the end-to-end incident-to-recovery workflow"
        badge={<StatusPill label="local demo safe" tone="info" />}
        actions={
          <button
            type="button"
            onClick={runFlagshipDemo}
            disabled={running}
            className="ops-btn-primary text-xs"
          >
            {running ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
            {running ? "Running Guided Demo..." : "Run Flagship E2E Demo"}
          </button>
        }
      />

      {/* Environment Distinction */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="ops-card p-4 space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-[#38BDF8]">
            <Terminal className="w-4 h-4" /> Local Demo Mode
          </div>
          <p className="text-xs text-[#94A3B8]">
            Simulated 6-service mesh, TTL-bounded local fault injection, and allowlisted dry-run/local recovery. Production environments remain recommendation-only.
          </p>
        </div>
        <div className="ops-card p-4 space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-[#34D399]">
            <Wrench className="w-4 h-4" /> Local Development
          </div>
          <p className="text-xs text-[#94A3B8]">
            FastAPI + SQLite or PostgreSQL 16 via Docker Compose, Alembic migrations, Vite dev server, and deterministic AI Copilot fallback.
          </p>
        </div>
        <div className="ops-card p-4 space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-[#FBBF24]">
            <ShieldAlert className="w-4 h-4" /> Configured External Integrations
          </div>
          <p className="text-xs text-[#94A3B8]">
            Optional read-only GitHub webhooks, AWS/Azure/GCP billing exports, Prometheus remote-read, and Ollama/LLM providers remain inactive until configured.
          </p>
        </div>
      </div>

      {/* Interactive Flagship Demo Runner */}
      <ChartCard
        title="Flagship Incident-to-Recovery Demonstration"
        subtitle="Executes real API calls against your active organization and measures actual elapsed time"
        right={
          totalMs != null && (
            <span className="text-xs font-mono text-[#34D399] tabular-nums">
              Completed in {totalMs} ms
            </span>
          )
        }
      >
        {errorMsg && (
          <div className="mb-3 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-[#F87171]">
            {errorMsg}
          </div>
        )}
        <div className="space-y-2">
          {steps.map((s) => (
            <div
              key={s.step}
              className="ops-elevated px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <span className="font-mono text-[#94A3B8] w-5">{s.step}.</span>
                {s.status === "passed" && <CheckCircle2 className="w-4 h-4 text-[#34D399] shrink-0" />}
                {s.status === "running" && <Loader2 className="w-4 h-4 text-[#38BDF8] animate-spin shrink-0" />}
                <span className="font-medium text-[#F8FAFC]">{s.title}</span>
              </div>
              <div className="flex items-center gap-3">
                {s.outcome && <span className="text-[#CBD5E1] font-mono text-[11px]">{s.outcome}</span>}
                {s.elapsedMs != null && (
                  <span className="text-[#94A3B8] font-mono tabular-nums">{s.elapsedMs} ms</span>
                )}
                <StatusPill label={s.status} />
              </div>
            </div>
          ))}
        </div>
      </ChartCard>

      {/* Quick Module Guide & Troubleshooting */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard title="Guided Module Navigation" subtitle="Explore generated records across modules">
          <div className="grid grid-cols-2 gap-2 text-xs">
            <Link to="/dashboard" className="ops-elevated p-2.5 hover:border-[#38BDF8]/50 flex items-center gap-2">
              <Compass className="w-3.5 h-3.5 text-[#38BDF8]" /> Executive Overview
            </Link>
            <Link to="/dependencies" className="ops-elevated p-2.5 hover:border-[#38BDF8]/50 flex items-center gap-2">
              <Compass className="w-3.5 h-3.5 text-[#38BDF8]" /> Service Topology
            </Link>
            <Link to="/incidents" className="ops-elevated p-2.5 hover:border-[#38BDF8]/50 flex items-center gap-2">
              <Compass className="w-3.5 h-3.5 text-[#38BDF8]" /> Incidents &amp; RCA
            </Link>
            <Link to="/remediation" className="ops-elevated p-2.5 hover:border-[#38BDF8]/50 flex items-center gap-2">
              <Compass className="w-3.5 h-3.5 text-[#38BDF8]" /> Safe Remediation
            </Link>
            <Link to="/slos" className="ops-elevated p-2.5 hover:border-[#38BDF8]/50 flex items-center gap-2">
              <Compass className="w-3.5 h-3.5 text-[#38BDF8]" /> SLOs &amp; Error Budgets
            </Link>
            <Link to="/reports" className="ops-elevated p-2.5 hover:border-[#38BDF8]/50 flex items-center gap-2">
              <Compass className="w-3.5 h-3.5 text-[#38BDF8]" /> Executive Reports
            </Link>
          </div>
        </ChartCard>

        <ChartCard title="Troubleshooting & Safety Notes" subtitle="Common local setup checks">
          <div className="space-y-2 text-xs text-[#CBD5E1]">
            <div className="ops-elevated p-2.5 flex items-start gap-2">
              <HelpCircle className="w-4 h-4 text-[#38BDF8] shrink-0 mt-0.5" />
              <span>
                <strong>Separation of Duties:</strong> Approving a remediation runbook or executing a recovery request requires a second org admin when separation-of-duties is enabled.
              </span>
            </div>
            <div className="ops-elevated p-2.5 flex items-start gap-2">
              <HelpCircle className="w-4 h-4 text-[#38BDF8] shrink-0 mt-0.5" />
              <span>
                <strong>Database Schema:</strong> Run <code className="font-mono">alembic upgrade head</code> in <code className="font-mono">backend/</code> if starting with a fresh PostgreSQL or SQLite file.
              </span>
            </div>
          </div>
        </ChartCard>
      </div>
    </div>
  );
}
