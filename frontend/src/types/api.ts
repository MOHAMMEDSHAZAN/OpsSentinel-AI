export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_super_admin: boolean;
  created_at: string;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  description: string;
  is_active: boolean;
  created_at: string;
  my_role?: string | null;
}

export interface OrganizationMember {
  id: string;
  organization_id: string;
  user_id: string;
  user_email: string;
  user_full_name: string;
  role_name: string;
  is_active: boolean;
  created_at: string;
}

export interface RoleInfo {
  name: string;
  description: string;
  permissions: string[];
}

export interface ServiceItem {
  id: string;
  organization_id: string;
  name: string;
  service_type: string;
  environment: string;
  owner_team: string;
  status: string;
  is_monitoring_paused: boolean;
  description: string;
  created_at: string;
  updated_at: string;
}

export interface MonitoringTarget {
  id: string;
  organization_id: string;
  service_id: string;
  name: string;
  target_url: string;
  is_demo_target: boolean;
  interval_seconds: number;
  latency_threshold_ms: number;
  is_paused: boolean;
  last_status: string;
  last_latency_ms: number | null;
  last_checked_at: string | null;
  created_at: string;
}

export interface HealthCheckResult {
  id: string;
  organization_id: string;
  target_id: string;
  status: string;
  status_code: number | null;
  latency_ms: number | null;
  error_message: string | null;
  checked_at: string;
}

export interface AuditLog {
  id: string;
  organization_id: string | null;
  actor_user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: string;
  created_at: string;
}

export interface MetricPoint {
  id: string;
  organization_id: string;
  service_id: string | null;
  service_name: string;
  metric_name: string;
  value: number;
  unit: string;
  labels_json: string;
  recorded_at: string;
}

export interface LogEntry {
  id: string;
  organization_id: string;
  service_id: string | null;
  service_name: string;
  level: string;
  message: string;
  trace_id: string | null;
  request_id: string | null;
  fingerprint: string;
  metadata_json: string;
  created_at: string;
}

export interface TraceSummary {
  trace_id: string;
  root_service: string;
  root_operation: string;
  span_count: number;
  total_duration_ms: number;
  has_errors: boolean;
  started_at: string;
}

export interface TraceSpan {
  id: string;
  organization_id: string;
  trace_id: string;
  span_id: string;
  parent_span_id: string | null;
  service_name: string;
  operation_name: string;
  status_code: number;
  is_error: boolean;
  duration_ms: number;
  attributes_json: string;
  started_at: string;
}

export interface ServiceDependency {
  id: string;
  organization_id: string;
  source_service: string;
  target_service: string;
  dependency_type: string;
  is_inferred: boolean;
  last_seen_at: string;
}

export interface DependencyGraph {
  nodes: string[];
  edges: ServiceDependency[];
}

export interface InfrastructureHost {
  id: string;
  organization_id: string;
  hostname: string;
  host_type: string;
  cpu_percent: number;
  memory_percent: number;
  disk_percent: number;
  status: string;
  last_heartbeat_at: string;
}

export interface DemoFaultState {
  service_name: string;
  fault_type: string;
  latency_ms: number;
  error_rate: number;
  expires_at: string;
}

export interface DemoServicesState {
  organization_id: string;
  demo_services: string[];
  active_faults: DemoFaultState[];
}

export interface DemoTrafficResult {
  requests_executed: number;
  errors_observed: number;
  trace_ids: string[];
  metrics_recorded: number;
  logs_recorded: number;
}
