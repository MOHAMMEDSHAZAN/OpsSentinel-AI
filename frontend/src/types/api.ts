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

export interface ModelVersion {
  id: string;
  organization_id: string;
  model_name: string;
  version: string;
  artifact_path: string | null;
  feature_names_json: string;
  training_samples: number;
  precision: number | null;
  recall: number | null;
  f1_score: number | null;
  pr_auc: number | null;
  false_positive_rate: number | null;
  detection_latency_ms: number | null;
  is_active: boolean;
  created_at: string;
}

export interface AnomalyRecord {
  id: string;
  organization_id: string;
  service_id: string | null;
  service_name: string;
  category: string;
  metric_name: string;
  observed_value: number;
  expected_baseline: number;
  anomaly_score: number;
  severity: string;
  model_version: string;
  status: string;
  supporting_evidence_json: string;
  detected_at: string;
}

export interface EarlyWarning {
  service_name: string;
  metric_name: string;
  current_value: number;
  slope_per_sample: number;
  projected_value_next_5: number;
  risk_level: string;
  message: string;
}

export interface AlertRule {
  id: string;
  organization_id: string;
  name: string;
  service_name: string;
  metric_name: string;
  threshold: number;
  comparison: string;
  severity: string;
  cooldown_seconds: number;
  is_enabled: boolean;
  created_at: string;
}

export interface AlertRecord {
  id: string;
  organization_id: string;
  rule_id: string | null;
  service_name: string;
  title: string;
  severity: string;
  fingerprint: string;
  status: string;
  occurrence_count: number;
  incident_id: string | null;
  first_seen_at: string;
  last_seen_at: string;
  acknowledged_at: string | null;
}

export interface Incident {
  id: string;
  organization_id: string;
  title: string;
  description: string;
  severity: string;
  status: string;
  affected_services_json: string;
  assigned_to_user_id: string | null;
  fault_onset_at: string | null;
  detected_at: string;
  acknowledged_at: string | null;
  resolved_at: string | null;
  resolution_notes: string;
  created_at: string;
  updated_at: string;
}

export interface IncidentEvent {
  id: string;
  organization_id: string;
  incident_id: string;
  actor_user_id: string | null;
  event_type: string;
  message: string;
  created_at: string;
}

export interface RootCauseReport {
  id: string;
  organization_id: string;
  incident_id: string;
  summary: string;
  most_likely_root_cause: string;
  confidence_label: string;
  candidates_json: string;
  affected_services_json: string;
  blast_radius_json: string;
  recommendations_json: string;
  generated_at: string;
}

export interface KnowledgeEntry {
  id: string;
  organization_id: string;
  source_incident_id: string | null;
  title: string;
  service_name: string;
  error_pattern: string;
  confirmed_root_cause: string;
  resolution_procedure: string;
  recovery_outcome: string;
  created_at: string;
}

export interface KnowledgeSearchMatch {
  id: string;
  source_incident_id: string | null;
  title: string;
  service_name: string;
  confirmed_root_cause: string;
  resolution_procedure: string;
  similarity_score: number;
}

export interface ReliabilityAnalytics {
  total_incidents: number;
  open_incidents: number;
  mttd_seconds: number | null;
  mtta_seconds: number | null;
  mttr_seconds: number | null;
  severity_distribution: Record<string, number>;
  service_incident_counts: Record<string, number>;
  total_alerts: number;
  total_alert_occurrences: number;
  alert_deduplication_rate: number;
}

export interface GitHubIntegration {
  id: string;
  organization_id: string;
  installation_name: string;
  account_login: string;
  auth_mode: string;
  is_connected: boolean;
  last_sync_at: string | null;
  created_at: string;
}

export interface ConnectedRepository {
  id: string;
  organization_id: string;
  integration_id: string;
  full_name: string;
  default_branch: string;
  is_active: boolean;
  last_synced_at: string | null;
  created_at: string;
}

export interface WorkflowRun {
  id: string;
  organization_id: string;
  repository_id: string;
  external_run_id: string;
  workflow_name: string;
  branch: string;
  commit_sha: string;
  status: string;
  conclusion: string | null;
  source: string;
  created_at: string;
}

export interface DeploymentItem {
  id: string;
  organization_id: string;
  repository_id: string | null;
  service_name: string;
  commit_sha: string;
  branch: string;
  release_version: string;
  previous_version: string | null;
  author: string;
  environment: string;
  status: string;
  source: string;
  has_db_migration: boolean;
  has_config_change: boolean;
  risk_score: number | null;
  risk_level: string | null;
  validation_outcome: string | null;
  health_outcome: string | null;
  deployed_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface DeploymentRiskAssessment {
  id: string;
  organization_id: string;
  deployment_id: string;
  policy_version: string;
  overall_score: number;
  risk_level: string;
  factors_json: string;
  missing_signals_json: string;
  recommended_action: string;
  assessed_at: string;
}

export interface CanaryExperiment {
  id: string;
  organization_id: string;
  deployment_id: string;
  service_name: string;
  stable_version: string;
  candidate_version: string;
  current_traffic_percent: number;
  stages_json: string;
  status: string;
  stable_metrics_json: string;
  candidate_metrics_json: string;
  rollback_recommended: boolean;
  reason: string;
  created_at: string;
  updated_at: string;
}

export interface FeatureFlag {
  id: string;
  organization_id: string;
  key: string;
  environment: string;
  is_enabled: boolean;
  rollout_percent: number;
  description: string;
  updated_by_user_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface DoraMetrics {
  data_source: string;
  window_days: number;
  total_deployments: number;
  deployment_frequency_per_day: number;
  deployment_success_rate: number;
  change_failure_rate: number;
  validation_failure_rate: number;
  avg_change_lead_time_seconds: number | null;
  avg_recovery_time_seconds: number | null;
  avg_approval_wait_seconds: number | null;
  risk_distribution: Record<string, number>;
}

export interface ScannerStatus {
  name: string;
  category: string;
  status: string;
  notes: string;
}

export interface SecurityScan {
  id: string;
  organization_id: string;
  scan_type: string;
  scanner_name: string;
  target_label: string;
  status: string;
  findings_count: number;
  duration_ms: number;
  error_message: string | null;
  started_at: string;
}

export interface SecurityFinding {
  id: string;
  organization_id: string;
  category: string;
  severity: string;
  status: string;
  title: string;
  description: string;
  file_path: string | null;
  line_number: number | null;
  vulnerability_id: string | null;
  package_name: string | null;
  installed_version: string | null;
  fixed_version: string | null;
  occurrence_count: number;
  priority_score: number;
  remediation: string;
}

export interface SbomDocument {
  id: string;
  organization_id: string;
  sbom_format: string;
  component_count: number;
  document_json: string;
  generated_at: string;
}

export interface TestRunItem {
  id: string;
  organization_id: string;
  suite_name: string;
  commit_sha: string | null;
  environment: string;
  total_tests: number;
  passed_tests: number;
  failed_tests: number;
  skipped_tests: number;
  duration_seconds: number;
  created_at: string;
}

export interface FlakyTestItem {
  test_identifier: string;
  executions: number;
  passes: number;
  failures: number;
  transitions: number;
  flakiness_score: number;
  reliability_score: number;
  recommendation: string;
}

export interface RecoveryRunbook {
  id: string;
  organization_id: string;
  name: string;
  description: string;
  incident_category: string;
  supported_service_type: string;
  action_id: string;
  risk_level: string;
  is_active: boolean;
  is_archived: boolean;
  created_at: string;
}

export interface RunbookVersion {
  id: string;
  organization_id: string;
  runbook_id: string;
  version_number: number;
  expected_outcome: string;
  verification_procedure: string;
  timeout_seconds: number;
  approval_status: string;
  is_immutable: boolean;
  created_at: string;
}

export interface RemediationRequest {
  id: string;
  organization_id: string;
  incident_id: string | null;
  runbook_id: string;
  runbook_version_id: string;
  action_id: string;
  target_service: string;
  target_environment: string;
  mode: string;
  status: string;
  dry_run_fingerprint: string | null;
  dry_run_report_json: string | null;
  verification_outcome: string | null;
  compensation_status: string | null;
  created_at: string;
}

export interface SafetyStatus {
  emergency_stop_active: boolean;
  emergency_stop_reason: string;
  circuit_breakers: Array<{
    target_service: string;
    consecutive_failures: number;
    is_open: boolean;
  }>;
}

export interface RecoveryAnalytics {
  data_source: string;
  total_requests: number;
  approved_requests: number;
  rejected_requests: number;
  succeeded_requests: number;
  failed_requests: number;
  recovery_success_rate: number;
  compensation_count: number;
}

export interface CloudResource {
  id: string;
  name: string;
  category: string;
  provider: string;
  region: string;
  service_name: string;
  allocated_cpu: number;
  allocated_memory_gb: number;
  avg_cpu_utilization: number;
  avg_memory_utilization: number;
  monthly_cost_cents: number;
  cost_source: string;
  environment: string;
}

export interface CostRecommendation {
  resource_id: string;
  resource_name: string;
  service_name: string;
  proposed_configuration: string;
  estimated_monthly_savings_cents: number;
  methodology: string;
}

export interface CostForecast {
  status: string;
  is_estimate: boolean;
  periods_observed: number;
  next_period_forecast_usd: number;
  mae_usd: number | null;
}

export interface SloEvaluation {
  slo_id: string;
  name: string;
  service_name: string;
  sli_type: string;
  target_percentage: number;
  status: string;
  observations: number;
  current_sli_percentage: number | null;
  remaining_error_budget_percentage: number | null;
  burn_rate: number | null;
}

export interface NotificationItem {
  id: string;
  category: string;
  severity: string;
  title: string;
  message: string;
  occurrence_count: number;
  status: string;
  last_seen_at: string;
}

export interface CopilotResponse {
  conversation_id: string;
  message_id: string;
  provider: string;
  answer: string;
  evidence: Array<{ type: string; id: string }>;
}

export interface ExecutiveSummary {
  generated_at: string;
  open_incidents: number;
  open_critical_security_findings: number;
  total_deployments: number;
  total_recorded_cost_cents: number;
  slo_count: number;
  slo_compliant_count: number;
}
