# Monitoring verification role

Validates component readiness, storage, private and public service boundaries, Prometheus targets and rules, dashboard PromQL, Grafana folders and dashboards, Alertmanager routing and inhibition, and steady-state firing alerts.

Optional controlled modes run the one-shot smoke alert and sequential Pod recovery tests. Both modes are disabled in `site.yml` and remove every temporary resource.

- Inputs: kubeconfig, inventory, dashboard JSON, Grafana Secret, live monitoring APIs
- Normal mutations: none
- Controlled test mutations: one temporary PrometheusRule and one Pod deletion at a time
- Failure boundary: any DOWN target, catalog drift, query error/empty result, routing mismatch, recovery regression, or PVC UID change
