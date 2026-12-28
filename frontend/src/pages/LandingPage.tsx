import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import {
  Activity,
  ArrowUpRight,
  ArrowRight,
  Bot,
  Cloud,
  GitBranch,
  Lock,
  Network,
  Server,
  ShieldAlert,
  ShieldCheck,
  Terminal,
  Wrench,
} from "lucide-react";

const CAPABILITIES = [
  {
    icon: Activity,
    title: "Real-Time Observability",
    desc: "Prometheus metrics, OpenTelemetry distributed traces, redacted centralized logs, and host resource telemetry.",
  },
  {
    icon: Network,
    title: "Hybrid Root Cause Analysis",
    desc: "Cycle-safe BFS/DFS dependency traversal combined with temporal correlation and TF-IDF incident knowledge retrieval.",
  },
  {
    icon: GitBranch,
    title: "Deployment Safety & Canary",
    desc: "HMAC-SHA256 GitHub webhooks, explainable 0-100 release risk scoring, approval gates, and DORA metrics.",
  },
  {
    icon: Lock,
    title: "DevSecOps & Test Intelligence",
    desc: "CycloneDX/SPDX SBOM generation, dependency vulnerability auditing, XXE-safe JUnit parsing, and flaky test detection.",
  },
  {
    icon: Wrench,
    title: "Human-Approved Remediation",
    desc: "Immutable versioned runbooks, allowlisted demo actions, dry-run fingerprinting, circuit breakers, and emergency stop.",
  },
  {
    icon: Cloud,
    title: "FinOps & SLO Error Budgets",
    desc: "Exact-cent billing import, rightsizing recommendations, burn-rate SLO/SLA tracking, and a grounded AI Operations Copilot.",
  },
];

const PROBLEMS_SOLVED = [
  "Production outages & silent microservice degradation",
  "Alert fatigue & slow manual root cause investigation",
  "Unsafe releases deployed without risk or CI verification",
  "Exposed credentials, unpatched dependencies & flaky tests",
  "Uncontrolled auto-remediation & overprovisioned cloud spend",
];

export function LandingPage() {
  const { isPublicDemo, startDemoSession } = useAuth();
  const navigate = useNavigate();
  const [startingDemo, setStartingDemo] = useState(false);
  const [demoError, setDemoError] = useState("");

  const handleTryDemo = async () => {
    setStartingDemo(true);
    setDemoError("");
    try {
      await startDemoSession();
      navigate("/getting-started");
    } catch (error) {
      setDemoError(error instanceof Error ? error.message : "Unable to start the demo. Please try again.");
    } finally {
      setStartingDemo(false);
    }
  };

  return (
    <div className="ops-landing min-h-screen flex flex-col">
      {/* Top Bar */}
      <header className="ops-marketing-nav sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 min-h-20 flex items-center justify-between gap-3">
          <Link to="/" className="flex items-center gap-2.5 font-semibold text-base">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#38BDF8]/15 border border-[#38BDF8]/30 text-[#38BDF8]">
              <ShieldCheck className="w-4 h-4" />
            </div>
            <span>OpsSentinel AI</span>
          </Link>
          <nav className="hidden md:flex items-center gap-6 text-xs font-medium text-[#CBD5E1]">
            <a href="#capabilities" className="hover:text-[#38BDF8]">Capabilities</a>
            <a href="#architecture" className="hover:text-[#38BDF8]">Architecture</a>
            <a href="#quickstart" className="hover:text-[#38BDF8]">Installation</a>
            <a
              href="https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI"
              target="_blank"
              rel="noreferrer"
              className="hover:text-[#38BDF8]"
            >
              GitHub
            </a>
          </nav>
          <div className="flex items-center gap-2.5">
            <Link
              to="/login"
              className="px-3.5 py-2 text-xs font-medium text-[#CBD5E1] hover:text-[#F8FAFC]"
            >
              Sign In
            </Link>
            <Link
              to="/register"
              className="px-4 py-2 text-xs font-semibold rounded-lg bg-[#38BDF8] hover:bg-sky-300 text-[#0B1120]"
            >
              Launch Workspace
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <main className="flex-1">
        <section className="ops-hero max-w-7xl mx-auto px-4 sm:px-6 py-16 lg:py-28 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-6 space-y-6">
            <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium bg-[#38BDF8]/10 text-[#38BDF8] border border-[#38BDF8]/30">
              Enterprise AIOps • Reliability • DevSecOps • FinOps
            </span>
            <h1 className="ops-hero-title">
              Unified Observability, Root Cause Analysis & Safe Remediation.
            </h1>
            <p className="text-base text-[#CBD5E1] leading-relaxed">
              OpsSentinel AI is a production-oriented enterprise operations platform built
              by Mohammed Shazan. It monitors authorized services, isolates multi-tenant
              organizations with 10-role RBAC, detects anomalies, correlates incidents,
              validates release safety, and enforces human-approved recovery workflows.
            </p>
            <div className="flex flex-wrap gap-3">
              {isPublicDemo && (
                <button
                  type="button"
                  disabled={startingDemo}
                  onClick={handleTryDemo}
                  className="px-5 py-2.5 rounded-lg bg-[#34D399] hover:bg-emerald-300 disabled:opacity-50 text-sm font-semibold text-[#0B1120]"
                >
                  {startingDemo ? "Provisioning Sandbox..." : "Try Isolated Public Demo"}
                </button>
              )}
              <Link
                to="/register"
                className="ops-marketing-cta"
              >
                Launch Workspace <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                to="/login"
                className="px-5 py-2.5 rounded-lg border border-[#263449] bg-[#111C2E] hover:bg-[#172539] text-sm font-medium text-[#F8FAFC]"
              >
                Sign In to Demo
              </Link>
              <a
                href="https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI"
                target="_blank"
                rel="noreferrer"
                className="px-5 py-2.5 rounded-lg border border-[#263449] hover:border-[#38BDF8]/50 text-sm font-medium text-[#CBD5E1]"
              >
                View Source on GitHub
              </a>
            </div>
            {demoError && <p role="alert" className="text-sm text-rose-300">{demoError}</p>}
          </div>

          {/* Original conceptual workflow illustration — do not imply live metrics. */}
          <div className="lg:col-span-6 min-w-0">
            <div className="ops-signal-art" aria-label="Conceptual operational data workflow, not live telemetry">
              <div className="ops-signal-grid" aria-hidden="true" />
              <div className="ops-orbit ops-orbit-one" aria-hidden="true" />
              <div className="ops-orbit ops-orbit-two" aria-hidden="true" />
              <div className="ops-signal-center">
                <ShieldCheck className="h-14 w-14 sm:h-20 sm:w-20" aria-hidden="true" />
                <strong>OpsSentinel</strong>
                <span>Reliability intelligence</span>
              </div>
              <div className="ops-signal-node ops-node-top"><Activity aria-hidden="true" /><span>Observe</span></div>
              <div className="ops-signal-node ops-node-right"><Network aria-hidden="true" /><span>Investigate</span></div>
              <div className="ops-signal-node ops-node-bottom"><Wrench aria-hidden="true" /><span>Recover safely</span></div>
              <div className="ops-signal-node ops-node-left"><ShieldCheck aria-hidden="true" /><span>Verify</span></div>
              <div className="ops-signal-caption">Conceptual reliability workflow</div>
            </div>
          </div>
        </section>

        {/* Problems Addressed */}
        <section className="ops-challenges py-10">
          <div className="max-w-7xl mx-auto px-4 sm:px-6">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-[#38BDF8] mb-4">
              Enterprise Challenges Addressed
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
              {PROBLEMS_SOLVED.map((problem) => (
                <div
                  key={problem}
                  className="rounded-lg border border-[#263449] bg-[#111C2E] p-3.5 text-xs text-[#CBD5E1] flex items-start gap-2"
                >
                  <ShieldAlert className="h-4 w-4 text-[#FBBF24] shrink-0 mt-0.5" />
                  <span>{problem}</span>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Capabilities */}
        <section id="capabilities" className="max-w-7xl mx-auto px-4 sm:px-6 py-20">
          <div className="mb-8">
            <h2 className="text-3xl sm:text-4xl font-bold tracking-tight text-[#F8FAFC]">Platform Capabilities</h2>
            <p className="mt-1 text-sm text-[#94A3B8]">
              Every module is backed by real database models, RBAC authorization, and automated tests.
            </p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {CAPABILITIES.map((cap) => (
              <div
                key={cap.title}
                className="ops-feature-card"
              >
                <div className="ops-feature-icon">
                  <cap.icon className="h-4 w-4" />
                </div>
                <h3 className="text-lg font-semibold text-[#F8FAFC]">{cap.title}</h3>
                <p className="mt-3 text-sm leading-relaxed text-[#94A3B8]">{cap.desc}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="max-w-7xl mx-auto px-4 sm:px-6 pb-20">
          <div className="ops-product-showcase grid gap-8 lg:grid-cols-12 items-center">
            <div className="lg:col-span-4">
              <h2 className="text-3xl font-bold tracking-tight text-[#F8FAFC]">From signal to resolution.</h2>
              <p className="mt-4 text-sm leading-relaxed text-[#CBD5E1]">Inspect the actual application, correlate operational evidence, and verify recovery without unsafe production automation.</p>
              <Link to="/login" className="ops-marketing-cta mt-6">Open workspace <ArrowUpRight className="h-4 w-4" aria-hidden="true" /></Link>
            </div>
            <figure className="lg:col-span-8 min-w-0">
              <img src="/screenshots/02-executive-overview.png" alt="OpsSentinel AI executive overview from the earlier documented release" className="w-full rounded-xl border border-[#263449]" loading="lazy" />
              <figcaption className="mt-2 text-xs text-[#94A3B8]">Existing application screenshot • historical release preview</figcaption>
            </figure>
          </div>
        </section>
        {/* Architecture & Quickstart */}
        <section id="architecture" className="border-t border-[#263449] bg-[#0E1628]/40 py-14">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 grid grid-cols-1 lg:grid-cols-2 gap-8">
            <div className="rounded-xl border border-[#263449] bg-[#111C2E] p-6 space-y-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#F8FAFC]">
                <Server className="h-4 w-4 text-[#38BDF8]" />
                <span>Modular Architecture & Guardrails</span>
              </div>
              <p className="text-xs text-[#CBD5E1] leading-relaxed">
                Telemetry flows from registered services and the 6-service local demo mesh into
                PostgreSQL/SQLite via SQLAlchemy 2.0 + Alembic, feeding statistical/ML anomaly
                detectors, BFS/DFS Root Cause Analysis, deployment risk gates, and allowlisted
                human-approved remediation.
              </p>
              <div className="rounded-lg bg-[#0B1120] border border-[#263449] p-3.5 text-xs text-[#94A3B8] space-y-1.5">
                <div className="font-semibold text-[#CBD5E1]">Explicit Scope & Limitations:</div>
                <div>• Active remediation targets registered local demo services only; production remains advisory.</div>
                <div>• Unavailable external scanners (Gitleaks/Trivy/Semgrep) report unavailable rather than faking findings.</div>
                <div>• AI Copilot uses deterministic grounded retrieval unless an external LLM provider is configured.</div>
              </div>
            </div>

            <div id="quickstart" className="rounded-xl border border-[#263449] bg-[#111C2E] p-6 space-y-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#F8FAFC]">
                <Terminal className="h-4 w-4 text-[#34D399]" />
                <span>Local & Docker Quickstart</span>
              </div>
              <pre className="rounded-lg bg-[#0B1120] border border-[#263449] p-4 text-xs font-mono text-[#CBD5E1] overflow-x-auto">
{`git clone https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI.git
cd OpsSentinel-AI
cp .env.example .env
docker compose up -d --build
# Backend API: http://localhost:8000/api/v1/health
# Web Console: http://localhost:8080`}
              </pre>
              <div className="flex items-center gap-2 text-xs text-[#94A3B8]">
                <Bot className="h-4 w-4 text-[#818CF8]" />
                <span>Includes Prometheus `/metrics`, OpenTelemetry spans, and 6-job GitHub Actions CI.</span>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-[#263449] py-6 px-4 sm:px-6">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[#94A3B8]">
          <div>
            OpsSentinel AI (v1.1.1) • Built by <span className="text-[#F8FAFC] font-medium">Mohammed Shazan</span> • MIT License
          </div>
          <div className="flex items-center gap-4">
            <a
              href="https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI"
              target="_blank"
              rel="noreferrer"
              className="hover:text-[#38BDF8]"
            >
              GitHub Repository
            </a>
            <Link to="/login" className="hover:text-[#38BDF8]">Sign In</Link>
            <Link to="/register" className="hover:text-[#38BDF8]">Register</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
