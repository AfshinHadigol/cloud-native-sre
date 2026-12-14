# PostgreSQL cluster role

This role converges `stage-postgresql` with three PostgreSQL 18 instances, one 10-GiB `local-path` PVC per instance, required hostname anti-affinity, one preferred synchronous standby, internal CloudNativePG Services, a native PodMonitor, custom metrics queries, dashboards, and alert rules. Direct superuser access is disabled. Observability resources are converged when the reviewed database catalog exists.
