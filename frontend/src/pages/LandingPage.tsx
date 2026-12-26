import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import {
  Activity,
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

  const handleTryDemo = async () => {
    setStartingDemo(true);
    try {
      await startDemoSession();
      navigate("/getting-started");
    } finally {
      setStartingDemo(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#0B1120] text-[#F8FAFC] flex flex-col">
      {/* Top Bar */}
      <header className="border-b border-[#263449] bg-[#0E1628]/90 backdrop-blur sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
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
        <section className="max-w-7xl mx-auto px-4 sm:px-6 py-14 lg:py-20 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-6 space-y-6">
            <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium bg-[#38BDF8]/10 text-[#38BDF8] border border-[#38BDF8]/30">
              Enterprise AIOps • Reliability • DevSecOps • FinOps
            </span>
            <h1 className="text-3xl sm:text-5xl font-bold tracking-tight text-[#F8FAFC] leading-tight">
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
                className="px-5 py-2.5 rounded-lg bg-[#38BDF8] hover:bg-sky-300 text-sm font-semibold text-[#0B1120]"
              >
                Launch Workspace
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
          </div>

          {/* Real Application Preview Frame */}
          <div className="lg:col-span-6">
            <div className="rounded-xl border border-[#263449] bg-[#111C2E] p-3 shadow-2xl">
              <div className="flex items-center justify-between border-b border-[#263449] pb-2.5 mb-3 px-1">
                <div className="flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-[#F87171]" />
                  <span className="h-2.5 w-2.5 rounded-full bg-[#FBBF24]" />
                  <span className="h-2.5 w-2.5 rounded-full bg-[#34D399]" />
                </div>
                <span className="text-[11px] font-mono text-[#94A3B8]">
                  opssentinel-ai / executive-overview
                </span>
              </div>
              <div className="rounded-lg overflow-hidden border border-[#263449] bg-[#0B1120]">
                <img
                  src="/screenshots/02-executive-overview.png"
                  alt="OpsSentinel AI Executive Overview Dashboard"
                  className="w-full h-auto block"
                  onError={(e) => {
                    e.currentTarget.style.display = "none";
                  }}
                />
                <div className="p-4 grid grid-cols-2 gap-3 text-xs">
                  <div className="rounded-lg bg-[#111C2E] border border-[#263449] p-3">
                    <div className="text-[#94A3B8]">Control Plane</div>
                    <div className="mt-1 font-semibold text-[#34D399] tabular-nums">
                      FastAPI + PostgreSQL 16 + Alembic
                    </div>
                  </div>
                  <div className="rounded-lg bg-[#111C2E] border border-[#263449] p-3">
                    <div className="text-[#94A3B8]">Detection & RCA</div>
                    <div className="mt-1 font-semibold text-[#38BDF8] tabular-nums">
                      6 ML Models + BFS/DFS Graph
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Problems Addressed */}
        <section className="border-y border-[#263449] bg-[#0E1628]/60 py-10">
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
        <section id="capabilities" className="max-w-7xl mx-auto px-4 sm:px-6 py-14">
          <div className="mb-8">
            <h2 className="text-2xl font-bold text-[#F8FAFC]">Platform Capabilities</h2>
            <p className="mt-1 text-sm text-[#94A3B8]">
              Every module is backed by real database models, RBAC authorization, and automated tests.
            </p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {CAPABILITIES.map((cap) => (
              <div
                key={cap.title}
                className="rounded-xl border border-[#263449] bg-[#111C2E] p-5 hover:border-[#38BDF8]/40 transition-colors"
              >
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#38BDF8]/10 text-[#38BDF8] mb-3">
                  <cap.icon className="h-4 w-4" />
                </div>
                <h3 className="text-sm font-semibold text-[#F8FAFC]">{cap.title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-[#94A3B8]">{cap.desc}</p>
              </div>
            ))}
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
                <span>Includes Prometheus `/metrics`, OpenTelemetry spans, and 5-job GitHub Actions CI.</span>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-[#263449] py-6 px-4 sm:px-6">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[#94A3B8]">
          <div>
            OpsSentinel AI (`v1.0.0-rc1`) • Built by <span className="text-[#F8FAFC] font-medium">Mohammed Shazan</span> • MIT License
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
