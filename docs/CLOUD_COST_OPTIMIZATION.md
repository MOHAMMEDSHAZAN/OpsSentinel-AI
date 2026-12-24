# Cloud Cost Optimization — OpsSentinel AI

- Identifies underutilized VMs/containers (`avg_cpu_utilization < 20%` and `avg_memory_utilization < 25%` with `allocated_cpu >= 2.0`).
- Proposes conservative 40% rightsizing savings as read-only estimates with reliability headroom notes.
- Never automatically resizes or terminates resources.
