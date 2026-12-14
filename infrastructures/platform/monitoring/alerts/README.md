# Platform alert catalog

The pinned kube-prometheus-stack rules cover node readiness and utilization, crash loops, Deployment/StatefulSet availability, PVC capacity, target health, and rule failures. The `k3s-platform-alerts` PrometheusRule adds only Stage-specific Kubernetes API 5xx/latency, CoreDNS actionable error ratio, Prometheus PVC utilization, and embedded-etcd member/leader/fsync/database-size conditions.

Every rule carries `severity`, `team=sre`, `environment=stage`, `component`, `cluster`, applicable namespace/service labels, a summary, description, dashboard reference, and a valid runbook URL.

Alertmanager routes critical, warning, info, and Watchdog traffic to internal assessment receivers. Critical alerts inhibit correlated warnings only when component, namespace, service, and cluster labels match.
