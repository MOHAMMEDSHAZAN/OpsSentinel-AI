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
