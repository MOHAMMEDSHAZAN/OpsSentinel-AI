import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "./App";
import { StatusBadge } from "./pages/DashboardPage";

describe("OpsSentinel AI Frontend", () => {
  it("renders the landing page with sign in and registration links", () => {
    render(<App />);
    expect(screen.getAllByText(/OpsSentinel AI/i).length).toBeGreaterThan(0);
    expect(
      screen.getByText(/Unified Observability, Root Cause Analysis & Safe Remediation/i)
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Launch Workspace/i })).toBeInTheDocument();
  });

  it("renders StatusBadge variants", () => {
    render(
      <div>
        <StatusBadge status="healthy" />
        <StatusBadge status="degraded" />
        <StatusBadge status="unhealthy" />
      </div>
    );
    expect(screen.getByText("healthy")).toBeInTheDocument();
    expect(screen.getByText("degraded")).toBeInTheDocument();
    expect(screen.getByText("unhealthy")).toBeInTheDocument();
  });
});
