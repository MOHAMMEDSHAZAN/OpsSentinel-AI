import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import App from "./App";
import { AuthProvider } from "./context/AuthContext";
import { AuthPage } from "./pages/AuthPage";
import { CopilotPage } from "./pages/CopilotPage";
import { StatusBadge } from "./pages/DashboardPage";
import { DeploymentsPage } from "./pages/DeploymentsPage";
import { DoraMetricsPage } from "./pages/DoraMetricsPage";
import { FinOpsPage } from "./pages/FinOpsPage";
import { IncidentsPage } from "./pages/IncidentsPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { RemediationPage } from "./pages/RemediationPage";
import { ReportsPage } from "./pages/ReportsPage";
import { RunbooksPage } from "./pages/RunbooksPage";
import { SbomPage } from "./pages/SbomPage";
import { SecurityPage } from "./pages/SecurityPage";
import { SloPage } from "./pages/SloPage";
import { TestReliabilityPage } from "./pages/TestReliabilityPage";

function renderWithProviders(ui: React.ReactNode) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <MemoryRouter>{ui}</MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

describe("OpsSentinel AI Frontend", () => {
  it("renders the landing page with sign in and registration links", () => {
    render(<App />);
    expect(screen.getAllByText(/OpsSentinel AI/i).length).toBeGreaterThan(0);
    expect(
      screen.getByText(/Unified Observability, Root Cause Analysis & Safe Remediation/i)
    ).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /Launch Workspace/i }).length).toBeGreaterThan(0);
    expect(screen.getByText("Conceptual reliability workflow")).toBeInTheDocument();
    expect(screen.getByText("Recover safely")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /earlier documented release/i })).toBeInTheDocument();
  });

  it("renders StatusBadge variants", () => {
    render(
      <div>
        <StatusBadge status="healthy" />
        <StatusBadge status="degraded" />
        <StatusBadge status="unhealthy" />
        <StatusBadge status="unknown" />
      </div>
    );
    expect(screen.getByText("healthy")).toBeInTheDocument();
    expect(screen.getByText("degraded")).toBeInTheDocument();
    expect(screen.getByText("unhealthy")).toBeInTheDocument();
    expect(screen.getByText("unknown")).toBeInTheDocument();
  });

  it("renders login and register modes of AuthPage", () => {
    const { unmount } = renderWithProviders(<AuthPage mode="login" />);
    expect(screen.getByText(/Sign in to your account/i)).toBeInTheDocument();
    unmount();

    renderWithProviders(<AuthPage mode="register" />);
    expect(screen.getByText(/Create your account/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Full Name/i)).toBeInTheDocument();
  });

  it("prompts to select an organization on Phase 3, 4 & 5 pages when none active", () => {
    renderWithProviders(
      <div>
        <IncidentsPage />
        <DeploymentsPage />
        <DoraMetricsPage />
        <SecurityPage />
        <SbomPage />
        <TestReliabilityPage />
        <RunbooksPage />
        <RemediationPage />
        <FinOpsPage />
        <SloPage />
        <NotificationsPage />
        <CopilotPage />
        <ReportsPage />
      </div>
    );
    expect(screen.getAllByText(/Select an organization first/i).length).toBe(13);
  });

  it("redirects unauthenticated /dashboard route back to login or landing", () => {
    window.history.pushState({}, "", "/dashboard");
    render(<App />);
    expect(screen.getAllByText(/OpsSentinel AI/i).length).toBeGreaterThan(0);
  });

  it("renders /login and /register routes via App router", () => {
    window.history.pushState({}, "", "/login");
    const { unmount } = render(<App />);
    expect(screen.getByText(/Sign in to your account/i)).toBeInTheDocument();
    unmount();

    window.history.pushState({}, "", "/register");
    render(<App />);
    expect(screen.getByText(/Create your account/i)).toBeInTheDocument();
  });
});
