# Monitoring stack role

Converges the pinned kube-prometheus-stack release through the K3s Helm Controller, creates the stable Grafana credential, configures private embedded-etcd discovery, provisions curated dashboards into real folders, and loads platform alert rules.

- Inputs: Terraform inventory, pinned chart metadata, dashboard JSON, templates, Stage credential field
- Mutations: monitoring namespace resources, HelmChart/HelmChartConfig, PVCs, Grafana Secret, dashboard ConfigMaps, ServiceMonitor, and PrometheusRule
- Failure boundary: chart reconciliation, component readiness, PVC binding, secret stability, or declarative resource convergence failure
- Verification: rollout/PVC readiness followed by the read-only monitoring verification role
