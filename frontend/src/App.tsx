import { Suspense, lazy } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "./components/AppLayout";
import { LoadingState } from "./components/ui";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AuthPage } from "./pages/AuthPage";
import { LandingPage } from "./pages/LandingPage";

const AlertsPage = lazy(() => import("./pages/AlertsPage").then((m) => ({ default: m.AlertsPage })));
const AnalyticsPage = lazy(() => import("./pages/AnalyticsPage").then((m) => ({ default: m.AnalyticsPage })));
const AnomaliesPage = lazy(() => import("./pages/AnomaliesPage").then((m) => ({ default: m.AnomaliesPage })));
const AuditLogsPage = lazy(() => import("./pages/AuditLogsPage").then((m) => ({ default: m.AuditLogsPage })));
const CopilotPage = lazy(() => import("./pages/CopilotPage").then((m) => ({ default: m.CopilotPage })));
const DashboardPage = lazy(() => import("./pages/DashboardPage").then((m) => ({ default: m.DashboardPage })));
const DependenciesPage = lazy(() => import("./pages/DependenciesPage").then((m) => ({ default: m.DependenciesPage })));
const DeploymentsPage = lazy(() => import("./pages/DeploymentsPage").then((m) => ({ default: m.DeploymentsPage })));
const DoraMetricsPage = lazy(() => import("./pages/DoraMetricsPage").then((m) => ({ default: m.DoraMetricsPage })));
const FeatureFlagsPage = lazy(() => import("./pages/FeatureFlagsPage").then((m) => ({ default: m.FeatureFlagsPage })));
const FinOpsPage = lazy(() => import("./pages/FinOpsPage").then((m) => ({ default: m.FinOpsPage })));
const GitHubPage = lazy(() => import("./pages/GitHubPage").then((m) => ({ default: m.GitHubPage })));
const IncidentsPage = lazy(() => import("./pages/IncidentsPage").then((m) => ({ default: m.IncidentsPage })));
const InfrastructurePage = lazy(() => import("./pages/InfrastructurePage").then((m) => ({ default: m.InfrastructurePage })));
const IntegrationsPage = lazy(() => import("./pages/IntegrationsPage").then((m) => ({ default: m.IntegrationsPage })));
const KnowledgeBasePage = lazy(() => import("./pages/KnowledgeBasePage").then((m) => ({ default: m.KnowledgeBasePage })));
const LogsPage = lazy(() => import("./pages/LogsPage").then((m) => ({ default: m.LogsPage })));
const MembersPage = lazy(() => import("./pages/MembersPage").then((m) => ({ default: m.MembersPage })));
const MetricsPage = lazy(() => import("./pages/MetricsPage").then((m) => ({ default: m.MetricsPage })));
const ModelTrainingPage = lazy(() => import("./pages/ModelTrainingPage").then((m) => ({ default: m.ModelTrainingPage })));
const MonitoringPage = lazy(() => import("./pages/MonitoringPage").then((m) => ({ default: m.MonitoringPage })));
const NotificationsPage = lazy(() => import("./pages/NotificationsPage").then((m) => ({ default: m.NotificationsPage })));
const OnboardingPage = lazy(() => import("./pages/OnboardingPage").then((m) => ({ default: m.OnboardingPage })));
const OrganizationsPage = lazy(() => import("./pages/OrganizationsPage").then((m) => ({ default: m.OrganizationsPage })));
const RemediationPage = lazy(() => import("./pages/RemediationPage").then((m) => ({ default: m.RemediationPage })));
const ReportsPage = lazy(() => import("./pages/ReportsPage").then((m) => ({ default: m.ReportsPage })));
const RunbooksPage = lazy(() => import("./pages/RunbooksPage").then((m) => ({ default: m.RunbooksPage })));
const SbomPage = lazy(() => import("./pages/SbomPage").then((m) => ({ default: m.SbomPage })));
const SecurityPage = lazy(() => import("./pages/SecurityPage").then((m) => ({ default: m.SecurityPage })));
const ServicesPage = lazy(() => import("./pages/ServicesPage").then((m) => ({ default: m.ServicesPage })));
const SloPage = lazy(() => import("./pages/SloPage").then((m) => ({ default: m.SloPage })));
const SystemHealthPage = lazy(() => import("./pages/SystemHealthPage").then((m) => ({ default: m.SystemHealthPage })));
const TestReliabilityPage = lazy(() => import("./pages/TestReliabilityPage").then((m) => ({ default: m.TestReliabilityPage })));
const TracesPage = lazy(() => import("./pages/TracesPage").then((m) => ({ default: m.TracesPage })));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15000,
      refetchOnWindowFocus: false,
    },
  },
});

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth();
  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <LoadingState label="Restoring authenticated workspace..." />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Suspense
            fallback={
              <div className="min-h-screen flex items-center justify-center p-6">
                <LoadingState label="Loading module..." />
              </div>
            }
          >
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/login" element={<AuthPage mode="login" />} />
              <Route path="/register" element={<AuthPage mode="register" />} />

              <Route
                element={
                  <ProtectedRoute>
                    <AppLayout />
                  </ProtectedRoute>
                }
              >
                <Route path="/dashboard" element={<DashboardPage />} />
                <Route path="/getting-started" element={<OnboardingPage />} />
                <Route path="/organizations" element={<OrganizationsPage />} />
                <Route path="/services" element={<ServicesPage />} />
                <Route path="/monitoring" element={<MonitoringPage />} />
                <Route path="/metrics" element={<MetricsPage />} />
                <Route path="/logs" element={<LogsPage />} />
                <Route path="/traces" element={<TracesPage />} />
                <Route path="/dependencies" element={<DependenciesPage />} />
                <Route path="/infrastructure" element={<InfrastructurePage />} />
                <Route path="/integrations" element={<IntegrationsPage />} />
                <Route path="/anomalies" element={<AnomaliesPage />} />
                <Route path="/ml-models" element={<ModelTrainingPage />} />
                <Route path="/alerts" element={<AlertsPage />} />
                <Route path="/incidents" element={<IncidentsPage />} />
                <Route path="/knowledge-base" element={<KnowledgeBasePage />} />
                <Route path="/analytics" element={<AnalyticsPage />} />
                <Route path="/github" element={<GitHubPage />} />
                <Route path="/deployments" element={<DeploymentsPage />} />
                <Route path="/feature-flags" element={<FeatureFlagsPage />} />
                <Route path="/dora" element={<DoraMetricsPage />} />
                <Route path="/security" element={<SecurityPage />} />
                <Route path="/sbom" element={<SbomPage />} />
                <Route path="/test-reliability" element={<TestReliabilityPage />} />
                <Route path="/runbooks" element={<RunbooksPage />} />
                <Route path="/remediation" element={<RemediationPage />} />
                <Route path="/finops" element={<FinOpsPage />} />
                <Route path="/slos" element={<SloPage />} />
                <Route path="/system-health" element={<SystemHealthPage />} />
                <Route path="/notifications" element={<NotificationsPage />} />
                <Route path="/copilot" element={<CopilotPage />} />
                <Route path="/reports" element={<ReportsPage />} />
                <Route path="/members" element={<MembersPage />} />
                <Route path="/audit-logs" element={<AuditLogsPage />} />
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
