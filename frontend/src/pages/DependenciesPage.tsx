import { FormEvent, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Network, Plus } from "lucide-react";
import ReactFlow, {
  Background,
  Controls,
  MarkerType,
  MiniMap,
  type Edge,
  type Node,
} from "reactflow";
import "reactflow/dist/style.css";
import { ChartCard, OrgRequiredBanner, PageHeader, StatusPill } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import type { DependencyGraph, ServiceDependency, ServiceItem } from "../types/api";

export function DependenciesPage() {
  const { activeOrg } = useAuth();
  const queryClient = useQueryClient();
  const [source, setSource] = useState("");
  const [target, setTarget] = useState("");
  const [depType, setDepType] = useState("http");
  const [selectedService, setSelectedService] = useState<string | null>(null);

  const graphQuery = useQuery({
    queryKey: ["dependencies", activeOrg?.id],
    queryFn: () =>
      apiRequest<DependencyGraph>(`/organizations/${activeOrg!.id}/observability/dependencies`),
    enabled: Boolean(activeOrg),
  });

  const servicesQuery = useQuery({
    queryKey: ["services-topo", activeOrg?.id],
    queryFn: () => apiRequest<ServiceItem[]>(`/organizations/${activeOrg!.id}/services`),
    enabled: Boolean(activeOrg),
  });

  const addMutation = useMutation({
    mutationFn: () =>
      apiRequest<ServiceDependency>(
        `/organizations/${activeOrg!.id}/observability/dependencies`,
        {
          method: "POST",
          body: JSON.stringify({
            source_service: source,
            target_service: target,
            dependency_type: depType,
          }),
        }
      ),
    onSuccess: () => {
      setSource("");
      setTarget("");
      void queryClient.invalidateQueries({ queryKey: ["dependencies", activeOrg?.id] });
    },
  });

  const rawNodes = graphQuery.data?.nodes ?? [];
  const rawEdges = graphQuery.data?.edges ?? [];
  const services = servicesQuery.data ?? [];

  const statusByName = useMemo(() => {
    const map = new Map<string, string>();
    for (const s of services) {
      map.set(s.name, s.status.toLowerCase());
    }
    return map;
  }, [services]);

  const { flowNodes, flowEdges } = useMemo(() => {
    const names = Array.from(
      new Set([
        ...rawNodes,
        ...rawEdges.flatMap((e) => [e.source_service, e.target_service]),
      ])
    );

    const nodes: Node[] = names.map((name, idx) => {
      const col = idx % 3;
      const row = Math.floor(idx / 3);
      const st = statusByName.get(name) ?? "healthy";
      const borderColor =
        st === "unhealthy" ? "#F87171" : st === "degraded" ? "#FBBF24" : "#34D399";
      const isHighlighted =
        selectedService === name ||
        rawEdges.some(
          (e) =>
            (e.source_service === selectedService && e.target_service === name) ||
            (e.target_service === selectedService && e.source_service === name)
        );

      return {
        id: name,
        position: { x: 40 + col * 240, y: 40 + row * 120 },
        data: { label: `${name} (${st})` },
        style: {
          background: "#111C2E",
          color: "#F8FAFC",
          border: `2px solid ${borderColor}`,
          borderRadius: 10,
          padding: "8px 12px",
          fontSize: 12,
          fontWeight: 600,
          opacity: selectedService && !isHighlighted ? 0.45 : 1,
        },
      };
    });

    const edges: Edge[] = rawEdges.map((e) => {
      const targetStatus = statusByName.get(e.target_service) ?? "healthy";
      const stroke =
        targetStatus === "unhealthy"
          ? "#F87171"
          : targetStatus === "degraded"
            ? "#FBBF24"
            : "#38BDF8";
      return {
        id: e.id,
        source: e.source_service,
        target: e.target_service,
        label: e.dependency_type,
        animated: targetStatus !== "healthy",
        style: { stroke, strokeWidth: 2 },
        labelStyle: { fill: "#CBD5E1", fontSize: 10 },
        markerEnd: { type: MarkerType.ArrowClosed, color: stroke },
      };
    });

    return { flowNodes: nodes, flowEdges: edges };
  }, [rawNodes, rawEdges, statusByName, selectedService]);

  if (!activeOrg) {
    return <OrgRequiredBanner />;
  }

  const upstream = selectedService
    ? rawEdges.filter((e) => e.target_service === selectedService).map((e) => e.source_service)
    : [];
  const downstream = selectedService
    ? rawEdges.filter((e) => e.source_service === selectedService).map((e) => e.target_service)
    : [];

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!source.trim() || !target.trim()) return;
    addMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Service Topology & Dependencies"
        subtitle="Interactive directed dependency graph with zoom, pan, fit-to-view, and blast-radius inspection"
        badge={
          <div className="flex items-center gap-2">
            <StatusPill label="healthy" tone="success" />
            <StatusPill label="degraded" tone="warning" />
            <StatusPill label="unhealthy" tone="critical" />
          </div>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <ChartCard
          className="lg:col-span-8"
          title="Interactive Service Graph"
          subtitle="Click any node to highlight upstream & downstream dependencies"
        >
          {flowNodes.length === 0 ? (
            <div className="h-[420px] flex flex-col items-center justify-center text-center text-xs text-[#94A3B8]">
              <Network className="w-8 h-8 text-[#38BDF8] mb-2" />
              No dependency edges yet. Generate demo traffic in Infrastructure or add an edge on the right.
            </div>
          ) : (
            <div className="h-[420px] rounded-lg border border-[#263449] bg-[#0B1120] overflow-hidden">
              <ReactFlow
                nodes={flowNodes}
                edges={flowEdges}
                fitView
                onNodeClick={(_, node) =>
                  setSelectedService((prev) => (prev === node.id ? null : node.id))
                }
              >
                <Background color="#263449" gap={18} />
                <Controls />
                <MiniMap
                  nodeColor="#38BDF8"
                  maskColor="rgba(11, 17, 32, 0.75)"
                  style={{ backgroundColor: "#0E1628" }}
                />
              </ReactFlow>
            </div>
          )}
        </ChartCard>

        <div className="lg:col-span-4 space-y-4">
          <ChartCard
            title="Selected Service Details"
            subtitle={selectedService ? `Inspecting ${selectedService}` : "Click a node in the graph"}
          >
            {selectedService ? (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#F8FAFC]">{selectedService}</span>
                  <StatusPill label={statusByName.get(selectedService) ?? "healthy"} />
                </div>
                <div>
                  <div className="text-[#94A3B8] mb-1">Upstream Callers ({upstream.length})</div>
                  <div className="flex flex-wrap gap-1.5">
                    {upstream.length ? (
                      upstream.map((u) => <StatusPill key={u} label={u} tone="info" />)
                    ) : (
                      <span className="text-[#94A3B8]">None (edge entry)</span>
                    )}
                  </div>
                </div>
                <div>
                  <div className="text-[#94A3B8] mb-1">Downstream Dependencies ({downstream.length})</div>
                  <div className="flex flex-wrap gap-1.5">
                    {downstream.length ? (
                      downstream.map((d) => <StatusPill key={d} label={d} tone="accent" />)
                    ) : (
                      <span className="text-[#94A3B8]">Leaf dependency</span>
                    )}
                  </div>
                </div>
              </div>
            ) : (
              <p className="text-xs text-[#94A3B8]">
                Select any service node in the topology canvas to inspect upstream callers, downstream dependencies, and health status.
              </p>
            )}
          </ChartCard>

          <ChartCard title="Register Dependency Edge" subtitle="Add a directed service link">
            <form onSubmit={handleSubmit} className="space-y-2.5">
              <input
                type="text"
                value={source}
                onChange={(e) => setSource(e.target.value)}
                placeholder="Source service (e.g. api-gateway)"
                className="ops-input w-full text-xs"
                required
              />
              <input
                type="text"
                value={target}
                onChange={(e) => setTarget(e.target.value)}
                placeholder="Target service (e.g. order-service)"
                className="ops-input w-full text-xs"
                required
              />
              <select
                value={depType}
                onChange={(e) => setDepType(e.target.value)}
                className="ops-input w-full text-xs"
              >
                <option value="http">HTTP / REST</option>
                <option value="grpc">gRPC</option>
                <option value="database">Database</option>
                <option value="queue">Message Queue</option>
              </select>
              <button type="submit" disabled={addMutation.isPending} className="ops-btn-primary w-full text-xs">
                <Plus className="w-3.5 h-3.5" /> Add Dependency
              </button>
            </form>
          </ChartCard>
        </div>
      </div>
    </div>
  );
}
