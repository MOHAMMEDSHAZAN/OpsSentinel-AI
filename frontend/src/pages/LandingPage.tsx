import { Link } from "react-router-dom";
import { Activity, Lock, Server, ShieldCheck } from "lucide-react";

export function LandingPage() {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <header className="border-b border-slate-800/80 px-6 py-4 flex items-center justify-between max-w-7xl w-full mx-auto">
        <div className="flex items-center gap-2.5 font-semibold text-lg">
          <ShieldCheck className="w-6 h-6 text-indigo-400" />
          <span>OpsSentinel AI</span>
        </div>
        <div className="flex items-center gap-3">
          <Link
            to="/login"
            className="px-4 py-2 text-sm font-medium text-slate-300 hover:text-white"
          >
            Sign In
          </Link>
          <Link
            to="/register"
            className="px-4 py-2 text-sm font-medium rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white"
          >
            Get Started
          </Link>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-6 py-16 flex flex-col justify-center">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 mb-6">
            Enterprise IT Reliability, Incident Management & DevSecOps
          </span>
          <h1 className="text-4xl sm:text-5xl font-bold tracking-tight text-white mb-6">
            Unified Observability, Root Cause Analysis & Safe Remediation.
          </h1>
          <p className="text-lg text-slate-400 mb-8 leading-relaxed">
            OpsSentinel AI monitors authorized services, isolates multi-tenant
            organizations with 10-role RBAC, detects anomalies, correlates
            incidents, and enforces human-approved recovery workflows.
          </p>
          <div className="flex flex-wrap gap-4">
            <Link
              to="/register"
              className="px-6 py-3 rounded-lg bg-indigo-600 hover:bg-indigo-500 font-medium text-white"
            >
              Launch Workspace
            </Link>
            <Link
              to="/login"
              className="px-6 py-3 rounded-lg border border-slate-700 hover:bg-slate-900 font-medium text-slate-200"
            >
              Sign In to Dashboard
            </Link>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-16">
          <div className="p-6 rounded-xl bg-slate-900/70 border border-slate-800">
            <Lock className="w-6 h-6 text-indigo-400 mb-3" />
            <h3 className="font-semibold text-white mb-2">Multi-Tenant RBAC</h3>
            <p className="text-sm text-slate-400">
              Strict organization-level data isolation, 10 enterprise roles,
              JWT refresh rotation, and immutable audit logs.
            </p>
          </div>
          <div className="p-6 rounded-xl bg-slate-900/70 border border-slate-800">
            <Server className="w-6 h-6 text-emerald-400 mb-3" />
            <h3 className="font-semibold text-white mb-2">SSRF-Safe Monitoring</h3>
            <p className="text-sm text-slate-400">
              Register services and health probes with strict URL validation
              separating local demo targets from external systems.
            </p>
          </div>
          <div className="p-6 rounded-xl bg-slate-900/70 border border-slate-800">
            <Activity className="w-6 h-6 text-amber-400 mb-3" />
            <h3 className="font-semibold text-white mb-2">Real-Time Telemetry</h3>
            <p className="text-sm text-slate-400">
              Live HTTP health checks, latency tracking, status history, and
              actionable reliability metrics.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
