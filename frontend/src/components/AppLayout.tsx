import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Bell,
  BellRing,
  BookMarked,
  BookOpen,
  Bot,
  BrainCircuit,
  Building2,
  ClipboardList,
  Cloud,
  Cpu,
  FileCode2,
  FileSpreadsheet,
  FileText,
  Flag,
  FlaskConical,
  Gauge,
  GitBranch,
  GitCommitHorizontal,
  LayoutDashboard,
  Lock,
  LogOut,
  Menu,
  Moon,
  Network,
  Rocket,
  Server,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Sun,
  Users,
  Wrench,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

const navItems = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { to: "/services", label: "Services", icon: Server },
  { to: "/monitoring", label: "Live Monitoring", icon: Activity },
  { to: "/metrics", label: "Metrics Explorer", icon: BarChart3 },
  { to: "/logs", label: "Logs Explorer", icon: FileText },
  { to: "/traces", label: "Trace Explorer", icon: GitCommitHorizontal },
  { to: "/dependencies", label: "Dependency Map", icon: Network },
  { to: "/infrastructure", label: "Infra & Demo Mesh", icon: Cpu },
  { to: "/anomalies", label: "AI Anomalies", icon: Sparkles },
  { to: "/ml-models", label: "ML Training & Eval", icon: BrainCircuit },
  { to: "/alerts", label: "Alerts", icon: Bell },
  { to: "/incidents", label: "Incidents & RCA", icon: ShieldAlert },
  { to: "/knowledge-base", label: "Knowledge Base", icon: BookOpen },
  { to: "/analytics", label: "Reliability Analytics", icon: Gauge },
  { to: "/github", label: "GitHub & CI/CD", icon: GitBranch },
  { to: "/deployments", label: "Deployments & Canary", icon: Rocket },
  { to: "/feature-flags", label: "Feature Flags", icon: Flag },
  { to: "/dora", label: "DORA Metrics", icon: BarChart3 },
  { to: "/security", label: "DevSecOps Security", icon: Lock },
  { to: "/sbom", label: "SBOM", icon: FileCode2 },
  { to: "/test-reliability", label: "Test Reliability", icon: FlaskConical },
  { to: "/runbooks", label: "Recovery Runbooks", icon: BookMarked },
  { to: "/remediation", label: "Safe Remediation", icon: Wrench },
  { to: "/finops", label: "Cloud FinOps", icon: Cloud },
  { to: "/slos", label: "SLOs & Error Budgets", icon: Gauge },
  { to: "/notifications", label: "Notifications", icon: BellRing },
  { to: "/copilot", label: "AI Copilot", icon: Bot },
  { to: "/reports", label: "Executive Reports", icon: FileSpreadsheet },
  { to: "/members", label: "Users & RBAC", icon: Users },
  { to: "/audit-logs", label: "Audit Logs", icon: ClipboardList },
  { to: "/organizations", label: "Organizations", icon: Building2 },
];

export function AppLayout() {
  const { user, organizations, activeOrg, selectOrganization, logout } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [isDark, setIsDark] = useState(() =>
    document.documentElement.classList.contains("dark")
  );
  const navigate = useNavigate();

  const toggleTheme = () => {
    const next = !isDark;
    setIsDark(next);
    document.documentElement.classList.toggle("dark", next);
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 transform transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="h-16 flex items-center justify-between px-5 border-b border-slate-200 dark:border-slate-800">
          <Link to="/dashboard" className="flex items-center gap-2.5 font-semibold text-base">
            <ShieldCheck className="w-6 h-6 text-indigo-500" />
            <span>OpsSentinel AI</span>
          </Link>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800"
            aria-label="Close sidebar"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-4 border-b border-slate-200 dark:border-slate-800">
          <label
            htmlFor="org-switcher"
            className="block text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5"
          >
            Active Organization
          </label>
          <select
            id="org-switcher"
            value={activeOrg?.id ?? ""}
            onChange={(e) => selectOrganization(e.target.value)}
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            {organizations.length === 0 ? (
              <option value="">No organizations</option>
            ) : (
              organizations.map((org) => (
                <option key={org.id} value={org.id}>
                  {org.name} ({org.my_role ?? "member"})
                </option>
              ))
            )}
          </select>
        </div>

        <nav className="p-3 space-y-1">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-indigo-50 text-indigo-600 dark:bg-indigo-500/15 dark:text-indigo-400"
                    : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                }`
              }
            >
              <Icon className="w-4 h-4" />
              {label}
            </NavLink>
          ))}
        </nav>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between px-4 lg:px-6">
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            className="lg:hidden p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
            aria-label="Open sidebar"
          >
            <Menu className="w-5 h-5" />
          </button>

          <div className="hidden lg:flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400">
            <span>Enterprise Reliability & DevSecOps Control Plane</span>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={toggleTheme}
              className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Toggle theme"
            >
              {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
            <div className="text-right hidden sm:block">
              <div className="text-sm font-medium">{user?.full_name}</div>
              <div className="text-xs text-slate-500 dark:text-slate-400">{user?.email}</div>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm font-medium border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <LogOut className="w-4 h-4" />
              <span className="hidden sm:inline">Logout</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
