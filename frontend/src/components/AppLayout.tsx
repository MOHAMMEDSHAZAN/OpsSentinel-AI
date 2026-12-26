import { useMemo, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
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
  ChevronDown,
  ChevronRight,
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
  PanelLeftClose,
  PanelLeftOpen,
  Plug,
  Rocket,
  Search,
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
import { apiRequest } from "../lib/api";

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

interface NavGroup {
  id: string;
  title: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    id: "command",
    title: "Command Center",
    items: [
      { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
      { to: "/getting-started", label: "Getting Started & Demo", icon: Sparkles },
      { to: "/notifications", label: "Notifications", icon: BellRing },
    ],
  },
  {
    id: "observability",
    title: "Observability",
    items: [
      { to: "/monitoring", label: "Observability", icon: Activity },
      { to: "/infrastructure", label: "Infrastructure", icon: Cpu },
      { to: "/metrics", label: "Metrics", icon: BarChart3 },
      { to: "/logs", label: "Logs", icon: FileText },
      { to: "/traces", label: "Distributed Traces", icon: GitCommitHorizontal },
      { to: "/dependencies", label: "Service Topology", icon: Network },
      { to: "/integrations", label: "Integration Health", icon: Plug },
      { to: "/services", label: "Services", icon: Server },
    ],
  },
  {
    id: "reliability",
    title: "AI & Reliability",
    items: [
      { to: "/anomalies", label: "AI Anomaly Detection", icon: Sparkles },
      { to: "/ml-models", label: "ML Training & Eval", icon: BrainCircuit },
      { to: "/alerts", label: "Alerts", icon: Bell },
      { to: "/incidents", label: "Incidents & RCA", icon: ShieldAlert },
      { to: "/knowledge-base", label: "Knowledge Base", icon: BookOpen },
      { to: "/analytics", label: "Reliability Analytics", icon: Gauge },
    ],
  },
  {
    id: "devsecops",
    title: "DevSecOps & Delivery",
    items: [
      { to: "/deployments", label: "Deployments", icon: Rocket },
      { to: "/github", label: "GitHub & CI/CD", icon: GitBranch },
      { to: "/feature-flags", label: "Feature Flags", icon: Flag },
      { to: "/dora", label: "DORA Metrics", icon: BarChart3 },
      { to: "/security", label: "DevSecOps", icon: Lock },
      { to: "/sbom", label: "SBOM", icon: FileCode2 },
      { to: "/test-reliability", label: "Software Test Reliability", icon: FlaskConical },
    ],
  },
  {
    id: "finops",
    title: "Recovery & FinOps",
    items: [
      { to: "/remediation", label: "Recovery Automation", icon: Wrench },
      { to: "/runbooks", label: "Runbook Library", icon: BookMarked },
      { to: "/finops", label: "Cloud FinOps", icon: Cloud },
      { to: "/slos", label: "SLO/SLA Management", icon: Gauge },
      { to: "/system-health", label: "System Health", icon: Activity },
      { to: "/copilot", label: "AI Operations Copilot", icon: Bot },
      { to: "/reports", label: "Enterprise Reports", icon: FileSpreadsheet },
    ],
  },
  {
    id: "settings",
    title: "Settings & Governance",
    items: [
      { to: "/members", label: "Settings & RBAC", icon: Users },
      { to: "/audit-logs", label: "Audit Logs", icon: ClipboardList },
      { to: "/organizations", label: "Organizations", icon: Building2 },
    ],
  },
];

const ALL_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

export function AppLayout() {
  const { user, organizations, activeOrg, selectOrganization, logout, isPublicDemo } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({
    command: true,
    observability: true,
    reliability: true,
    devsecops: true,
    finops: true,
    settings: true,
  });
  const [environment, setEnvironment] = useState<string>("all");
  const [globalQuery, setGlobalQuery] = useState("");
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const [isDark, setIsDark] = useState(() =>
    document.documentElement.classList.contains("dark")
  );

  const location = useLocation();
  const navigate = useNavigate();

  const { data: notifEvents = [] } = useQuery<Array<{ id: string }>>({
    queryKey: ["layout-notifications", activeOrg?.id],
    queryFn: async () => {
      if (!activeOrg) return [];
      return apiRequest<Array<{ id: string }>>(
        `/organizations/${activeOrg.id}/enterprise/notifications`
      );
    },
    enabled: Boolean(activeOrg),
    staleTime: 30000,
  });

  const activeRouteLabel = useMemo(() => {
    const found = ALL_ITEMS.find((i) => location.pathname.startsWith(i.to));
    return found?.label ?? "Workspace";
  }, [location.pathname]);

  const searchResults = useMemo(() => {
    const q = globalQuery.trim().toLowerCase();
    if (!q) return [];
    return ALL_ITEMS.filter((item) => item.label.toLowerCase().includes(q)).slice(0, 6);
  }, [globalQuery]);

  const toggleTheme = () => {
    const next = !isDark;
    setIsDark(next);
    document.documentElement.classList.toggle("dark", next);
  };

  const toggleGroup = (id: string) => {
    setOpenGroups((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const handleLogout = async () => {
    setProfileMenuOpen(false);
    await logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen flex bg-[#F8FAFC] dark:bg-[#0B1120] text-[#0F172A] dark:text-[#F8FAFC]">
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/60 lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Left Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex flex-col bg-white dark:bg-[#0E1628] border-r border-[#E2E8F0] dark:border-[#263449] transition-all duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        } ${collapsed ? "lg:w-[72px]" : "w-64"}`}
      >
        <div className="h-16 flex items-center justify-between px-4 border-b border-[#E2E8F0] dark:border-[#263449] shrink-0">
          <Link to="/dashboard" className="flex items-center gap-2.5 min-w-0">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-sky-500/15 text-[#0284C7] dark:text-[#38BDF8]">
              <ShieldCheck className="w-5 h-5" />
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <div className="font-semibold text-sm tracking-tight truncate">OpsSentinel AI</div>
                <div className="text-[10px] font-medium uppercase tracking-wider text-[#64748B] dark:text-[#94A3B8]">
                  Enterprise AIOps
                </div>
              </div>
            )}
          </Link>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="lg:hidden p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-[#172539]"
            aria-label="Close sidebar"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {!collapsed && (
          <div className="p-3 border-b border-[#E2E8F0] dark:border-[#263449] shrink-0">
            <label
              htmlFor="sidebar-org-switcher"
              className="block text-[10px] font-semibold uppercase tracking-wider text-[#64748B] dark:text-[#94A3B8] mb-1.5"
            >
              Organization
            </label>
            <select
              id="sidebar-org-switcher"
              value={activeOrg?.id ?? ""}
              onChange={(e) => selectOrganization(e.target.value)}
              className="ops-input w-full py-1.5 text-xs"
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
        )}

        <nav className="flex-1 overflow-y-auto p-2.5 space-y-3" aria-label="Primary navigation">
          {NAV_GROUPS.map((group) => {
            const isOpen = openGroups[group.id] ?? true;
            return (
              <div key={group.id}>
                {!collapsed && (
                  <button
                    type="button"
                    onClick={() => toggleGroup(group.id)}
                    className="w-full flex items-center justify-between px-2 py-1 text-[11px] font-semibold uppercase tracking-wider text-[#64748B] dark:text-[#94A3B8] hover:text-[#0F172A] dark:hover:text-[#F8FAFC]"
                  >
                    <span>{group.title}</span>
                    {isOpen ? (
                      <ChevronDown className="w-3.5 h-3.5" />
                    ) : (
                      <ChevronRight className="w-3.5 h-3.5" />
                    )}
                  </button>
                )}
                {(collapsed || isOpen) && (
                  <div className="mt-1 space-y-0.5">
                    {group.items.map(({ to, label, icon: Icon }) => (
                      <NavLink
                        key={to}
                        to={to}
                        title={collapsed ? label : undefined}
                        onClick={() => setMobileOpen(false)}
                        className={({ isActive }) =>
                          `flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-[13px] font-medium transition-colors ${
                            collapsed ? "justify-center" : ""
                          } ${
                            isActive
                              ? "bg-[#22D3EE] text-[#0B1120] font-semibold shadow-sm"
                              : "text-[#475569] dark:text-[#CBD5E1] hover:bg-slate-100 dark:hover:bg-[#172539] border border-transparent"
                          }`
                        }
                      >
                        <Icon className="w-4 h-4 shrink-0" />
                        {!collapsed && <span className="truncate">{label}</span>}
                      </NavLink>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </nav>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 sticky top-0 z-20 bg-white/95 dark:bg-[#0E1628]/95 backdrop-blur border-b border-[#E2E8F0] dark:border-[#263449] flex items-center justify-between gap-3 px-4 lg:px-6">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-[#172539]"
              aria-label="Open sidebar"
            >
              <Menu className="w-5 h-5" />
            </button>
            <button
              type="button"
              onClick={() => setCollapsed((c) => !c)}
              className="hidden lg:inline-flex p-2 rounded-lg text-[#475569] dark:text-[#94A3B8] hover:bg-slate-100 dark:hover:bg-[#172539]"
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            >
              {collapsed ? (
                <PanelLeftOpen className="w-4 h-4" />
              ) : (
                <PanelLeftClose className="w-4 h-4" />
              )}
            </button>

            <nav aria-label="Breadcrumb" className="hidden sm:flex items-center gap-1.5 text-xs">
              <Link
                to="/dashboard"
                className="text-[#64748B] dark:text-[#94A3B8] hover:text-[#38BDF8]"
              >
                OpsSentinel AI
              </Link>
              <ChevronRight className="w-3.5 h-3.5 text-[#94A3B8]" />
              <span className="font-medium text-[#0F172A] dark:text-[#F8FAFC] truncate">
                {activeRouteLabel}
              </span>
            </nav>
          </div>

          {/* Global Quick Search */}
          <div className="relative flex-1 max-w-xs hidden md:block">
            <Search className="w-3.5 h-3.5 text-[#94A3B8] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="search"
              value={globalQuery}
              onChange={(e) => setGlobalQuery(e.target.value)}
              placeholder="Jump to module (e.g. FinOps, Traces, SLO)..."
              aria-label="Global module search"
              className="ops-input w-full pl-8 pr-3 py-1.5 text-xs"
            />
            {searchResults.length > 0 && (
              <div className="absolute left-0 right-0 mt-1 ops-card p-1 shadow-xl z-50">
                {searchResults.map((item) => (
                  <button
                    key={item.to}
                    type="button"
                    onClick={() => {
                      setGlobalQuery("");
                      navigate(item.to);
                    }}
                    className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-md text-xs text-left hover:bg-slate-100 dark:hover:bg-[#172539]"
                  >
                    <item.icon className="w-3.5 h-3.5 text-[#38BDF8]" />
                    <span>{item.label}</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Right Controls */}
          <div className="flex items-center gap-2 shrink-0">
            {isPublicDemo && (
              <span
                title="Isolated ephemeral public demo workspace with synthetic telemetry (auto-expires after 24h)"
                className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-[#38BDF8]/15 text-[#0284C7] dark:text-[#38BDF8] border border-[#38BDF8]/30"
              >
                <span className="h-1.5 w-1.5 rounded-full bg-[#34D399]" />
                Public Demo Sandbox
              </span>
            )}
            <select
              aria-label="Current environment filter"
              value={environment}
              onChange={(e) => setEnvironment(e.target.value)}
              className="hidden xl:block ops-input py-1 px-2.5 text-xs"
            >
              <option value="all">Env: All</option>
              <option value="production">Env: Production</option>
              <option value="staging">Env: Staging</option>
              <option value="development">Env: Local Demo</option>
            </select>

            <Link
              to="/notifications"
              className="relative p-2 rounded-lg border border-[#E2E8F0] dark:border-[#263449] hover:bg-slate-100 dark:hover:bg-[#172539]"
              aria-label="Notifications"
            >
              <Bell className="w-4 h-4 text-[#475569] dark:text-[#CBD5E1]" />
              {notifEvents.length > 0 && (
                <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-[#38BDF8] text-[#0B1120] text-[10px] font-bold flex items-center justify-center tabular-nums">
                  {notifEvents.length > 99 ? "99+" : notifEvents.length}
                </span>
              )}
            </Link>

            <button
              type="button"
              onClick={toggleTheme}
              className="p-2 rounded-lg border border-[#E2E8F0] dark:border-[#263449] hover:bg-slate-100 dark:hover:bg-[#172539]"
              aria-label="Toggle color theme"
            >
              {isDark ? (
                <Sun className="w-4 h-4 text-[#FBBF24]" />
              ) : (
                <Moon className="w-4 h-4 text-[#475569]" />
              )}
            </button>

            <div className="relative">
              <button
                type="button"
                onClick={() => setProfileMenuOpen((o) => !o)}
                className="flex items-center gap-2 pl-2 pr-2.5 py-1.5 rounded-lg border border-[#E2E8F0] dark:border-[#263449] hover:bg-slate-100 dark:hover:bg-[#172539]"
                aria-label="User profile menu"
              >
                <div className="h-6 w-6 rounded-full bg-sky-500/20 text-[#0284C7] dark:text-[#38BDF8] text-xs font-semibold flex items-center justify-center">
                  {(user?.full_name ?? "O").charAt(0).toUpperCase()}
                </div>
                <div className="hidden sm:block text-left leading-tight">
                  <div className="text-xs font-medium max-w-[110px] truncate">{user?.full_name}</div>
                  <div className="text-[10px] text-[#64748B] dark:text-[#94A3B8]">
                    {activeOrg?.my_role ?? "authenticated"}
                  </div>
                </div>
                <ChevronDown className="w-3.5 h-3.5 text-[#94A3B8]" />
              </button>

              {profileMenuOpen && (
                <div className="absolute right-0 mt-1.5 w-56 ops-card p-2 shadow-xl z-50 space-y-1">
                  <div className="px-2.5 py-1.5 border-b border-[#E2E8F0] dark:border-[#263449]">
                    <div className="text-xs font-semibold truncate">{user?.full_name}</div>
                    <div className="text-[11px] text-[#64748B] dark:text-[#94A3B8] truncate">
                      {user?.email}
                    </div>
                  </div>
                  <Link
                    to="/organizations"
                    onClick={() => setProfileMenuOpen(false)}
                    className="flex items-center gap-2 px-2.5 py-1.5 rounded-md text-xs hover:bg-slate-100 dark:hover:bg-[#172539]"
                  >
                    <Building2 className="w-3.5 h-3.5" />
                    Organizations
                  </Link>
                  <Link
                    to="/members"
                    onClick={() => setProfileMenuOpen(false)}
                    className="flex items-center gap-2 px-2.5 py-1.5 rounded-md text-xs hover:bg-slate-100 dark:hover:bg-[#172539]"
                  >
                    <Users className="w-3.5 h-3.5" />
                    Users & RBAC
                  </Link>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-md text-xs text-rose-500 hover:bg-rose-500/10"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                    Sign Out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
