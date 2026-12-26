"""Enterprise 10-role RBAC definitions and permission mappings."""

from enum import StrEnum


class RoleName(StrEnum):
    """The 10 enterprise roles supported by OpsSentinel AI."""

    SUPER_ADMIN = "super_admin"
    ORG_ADMIN = "org_admin"
    SRE = "sre"
    DEVOPS_ENGINEER = "devops_engineer"
    SOFTWARE_DEVELOPER = "software_developer"
    SECURITY_ENGINEER = "security_engineer"
    CLOUD_ENGINEER = "cloud_engineer"
    INCIDENT_MANAGER = "incident_manager"
    QA_ENGINEER = "qa_engineer"
    READ_ONLY_AUDITOR = "read_only_auditor"


ROLE_DESCRIPTIONS: dict[str, str] = {
    RoleName.SUPER_ADMIN.value: "Platform-wide super administrator",
    RoleName.ORG_ADMIN.value: "Organization administrator with full tenant control",
    RoleName.SRE.value: "Site Reliability Engineer managing services, monitoring, incidents, and SLOs",
    RoleName.DEVOPS_ENGINEER.value: "DevOps Engineer managing deployments, CI/CD, and infrastructure",
    RoleName.SOFTWARE_DEVELOPER.value: "Software Developer viewing services, logs, traces, and tests",
    RoleName.SECURITY_ENGINEER.value: "Security Engineer managing scans, vulnerabilities, and audit logs",
    RoleName.CLOUD_ENGINEER.value: "Cloud Engineer managing infrastructure and cost optimization",
    RoleName.INCIDENT_MANAGER.value: "Incident Manager coordinating incidents, alerts, and runbooks",
    RoleName.QA_ENGINEER.value: "QA Engineer managing test reliability and release verification",
    RoleName.READ_ONLY_AUDITOR.value: "Read-only Auditor with view access to compliance and audit logs",
}


class Permission(StrEnum):
    """Granular backend-enforced permissions."""

    ORG_READ = "org:read"
    ORG_MANAGE = "org:manage"
    MEMBERS_READ = "members:read"
    MEMBERS_MANAGE = "members:manage"
    SERVICES_READ = "services:read"
    SERVICES_WRITE = "services:write"
    MONITORING_READ = "monitoring:read"
    MONITORING_WRITE = "monitoring:write"
    MONITORING_CHECK = "monitoring:check"
    AUDIT_READ = "audit:read"
    INCIDENTS_READ = "incidents:read"
    INCIDENTS_WRITE = "incidents:write"
    SECURITY_READ = "security:read"
    SECURITY_WRITE = "security:write"
    REMEDIATION_APPROVE = "remediation:approve"


ALL_PERMISSIONS: frozenset[Permission] = frozenset(Permission)

ROLE_PERMISSIONS: dict[str, frozenset[Permission]] = {
    RoleName.SUPER_ADMIN.value: ALL_PERMISSIONS,
    RoleName.ORG_ADMIN.value: ALL_PERMISSIONS,
    RoleName.SRE.value: frozenset(
        {
            Permission.ORG_READ,
            Permission.MEMBERS_READ,
            Permission.SERVICES_READ,
            Permission.SERVICES_WRITE,
            Permission.MONITORING_READ,
            Permission.MONITORING_WRITE,
            Permission.MONITORING_CHECK,
            Permission.INCIDENTS_READ,
            Permission.INCIDENTS_WRITE,
            Permission.REMEDIATION_APPROVE,
            Permission.AUDIT_READ,
        }
    ),
    RoleName.DEVOPS_ENGINEER.value: frozenset(
        {
            Permission.ORG_READ,
            Permission.MEMBERS_READ,
            Permission.SERVICES_READ,
            Permission.SERVICES_WRITE,
            Permission.MONITORING_READ,
            Permission.MONITORING_WRITE,
            Permission.MONITORING_CHECK,
            Permission.INCIDENTS_READ,
            Permission.REMEDIATION_APPROVE,
        }
    ),
    RoleName.SOFTWARE_DEVELOPER.value: frozenset(
        {
            Permission.ORG_READ,
            Permission.MEMBERS_READ,
            Permission.SERVICES_READ,
            Permission.MONITORING_READ,
            Permission.INCIDENTS_READ,
        }
    ),
    RoleName.SECURITY_ENGINEER.value: frozenset(
        {
            Permission.ORG_READ,
            Permission.MEMBERS_READ,
            Permission.SERVICES_READ,
            Permission.MONITORING_READ,
            Permission.SECURITY_READ,
            Permission.SECURITY_WRITE,
            Permission.AUDIT_READ,
        }
    ),
    RoleName.CLOUD_ENGINEER.value: frozenset(
        {
            Permission.ORG_READ,
            Permission.MEMBERS_READ,
            Permission.SERVICES_READ,
            Permission.SERVICES_WRITE,
            Permission.MONITORING_READ,
            Permission.MONITORING_WRITE,
        }
    ),
    RoleName.INCIDENT_MANAGER.value: frozenset(
        {
            Permission.ORG_READ,
            Permission.MEMBERS_READ,
            Permission.SERVICES_READ,
            Permission.MONITORING_READ,
            Permission.MONITORING_CHECK,
            Permission.INCIDENTS_READ,
            Permission.INCIDENTS_WRITE,
            Permission.REMEDIATION_APPROVE,
            Permission.AUDIT_READ,
        }
    ),
    RoleName.QA_ENGINEER.value: frozenset(
        {
            Permission.ORG_READ,
            Permission.MEMBERS_READ,
            Permission.SERVICES_READ,
            Permission.MONITORING_READ,
            Permission.MONITORING_CHECK,
        }
    ),
    RoleName.READ_ONLY_AUDITOR.value: frozenset(
        {
            Permission.ORG_READ,
            Permission.MEMBERS_READ,
            Permission.SERVICES_READ,
            Permission.MONITORING_READ,
            Permission.INCIDENTS_READ,
            Permission.SECURITY_READ,
            Permission.AUDIT_READ,
        }
    ),
}


def role_has_permission(role_name: str, permission: Permission) -> bool:
    """Return True if the given role grants the required permission."""
    perms = ROLE_PERMISSIONS.get(role_name, frozenset())
    return permission in perms
