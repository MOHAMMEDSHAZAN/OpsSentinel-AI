import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "./components/AppLayout";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AlertsPage } from "./pages/AlertsPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { AnomaliesPage } from "./pages/AnomaliesPage";
import { AuditLogsPage } from "./pages/AuditLogsPage";
import { AuthPage } from "./pages/AuthPage";
import { CopilotPage } from "./pages/CopilotPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DependenciesPage } from "./pages/DependenciesPage";
import { DeploymentsPage } from "./pages/DeploymentsPage";
import { DoraMetricsPage } from "./pages/DoraMetricsPage";
import { FeatureFlagsPage } from "./pages/FeatureFlagsPage";
import { FinOpsPage } from "./pages/FinOpsPage";
import { GitHubPage } from "./pages/GitHubPage";
import { IncidentsPage } from "./pages/IncidentsPage";
import { InfrastructurePage } from "./pages/InfrastructurePage";
import { KnowledgeBasePage } from "./pages/KnowledgeBasePage";
import { LandingPage } from "./pages/LandingPage";
import { LogsPage } from "./pages/LogsPage";
import { MembersPage } from "./pages/MembersPage";
import { MetricsPage } from "./pages/MetricsPage";
import { ModelTrainingPage } from "./pages/ModelTrainingPage";
import { MonitoringPage } from "./pages/MonitoringPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { OrganizationsPage } from "./pages/OrganizationsPage";
import { RemediationPage } from "./pages/RemediationPage";
import { ReportsPage } from "./pages/ReportsPage";
import { RunbooksPage } from "./pages/RunbooksPage";
import { SbomPage } from "./pages/SbomPage";
import { SecurityPage } from "./pages/SecurityPage";
import { ServicesPage } from "./pages/ServicesPage";
import { SloPage } from "./pages/SloPage";
import { TestReliabilityPage } from "./pages/TestReliabilityPage";
import { TracesPage } from "./pages/TracesPage";

const queryClient = new QueryClient();

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth();
  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">
        Loading workspace...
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
              <Route path="/organizations" element={<OrganizationsPage />} />
              <Route path="/services" element={<ServicesPage />} />
              <Route path="/monitoring" element={<MonitoringPage />} />
              <Route path="/metrics" element={<MetricsPage />} />
              <Route path="/logs" element={<LogsPage />} />
              <Route path="/traces" element={<TracesPage />} />
              <Route path="/dependencies" element={<DependenciesPage />} />
              <Route path="/infrastructure" element={<InfrastructurePage />} />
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
              <Route path="/notifications" element={<NotificationsPage />} />
              <Route path="/copilot" element={<CopilotPage />} />
              <Route path="/reports" element={<ReportsPage />} />
              <Route path="/members" element={<MembersPage />} />
              <Route path="/audit-logs" element={<AuditLogsPage />} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
