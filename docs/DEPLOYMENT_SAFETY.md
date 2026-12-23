# Deployment Safety & Validation — OpsSentinel AI

## Lifecycle State Machine (`backend/app/deployments/risk_engine.py`)
- States: `Requested`, `Validating`, `Checks Failed`, `Awaiting Approval`, `Approved`, `Deploying`, `Monitoring`, `Succeeded`, `Failed`, `Rollback Recommended`, `Rolled Back`, `Cancelled`.
- **Pre-Deployment Validation:** Checks CI workflow conclusions (`WorkflowRunRecord`) and deployment risk level. Failed CI checks automatically transition the deployment to `Checks Failed`. Production or High/Critical risk deployments transition to `Awaiting Approval`.
- **Release Approvals:** Enforces separation of duties (requester cannot self-approve production releases), `commit_sha` binding (stale approvals are rejected if commit changes), and 24-hour expiration.
