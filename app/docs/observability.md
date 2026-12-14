# Application observability

## Metrics

The application exposes Prometheus exposition data through `GET /metrics`. Metric labels use a bounded vocabulary to control cardinality.

| Area | Metrics |
| --- | --- |
| HTTP traffic | `ip_country_http_requests_total`, labeled by method, route, and status code |
| HTTP latency | `ip_country_http_request_duration_seconds` histogram |
| Cache behavior | `ip_country_lookup_total`, labeled by source and result |
| Provider dependency | `ip_country_provider_requests_total`, `ip_country_provider_errors_total`, and `ip_country_provider_request_duration_seconds` |
| Database dependency | `ip_country_database_operations_total`, `ip_country_database_errors_total`, and `ip_country_database_operation_duration_seconds` |
| Build identity | `ip_country_build_info`, labeled by application version |

Liveness, readiness, and metrics requests are excluded from HTTP request metrics so health polling does not distort application traffic.

## Alert runbooks

Alert source is [`application-rules.json`](../deploy/monitoring/prometheus-rules/application-rules.json). Every alert carries severity, `team=sre`, `environment=stage`, component, Namespace, service, cluster, summary, description, this runbook URL, and dashboard UID `ip-country-api-overview`. Run diagnostics through the restricted application kubeconfig when possible, never print Secret values, and escalate immediately for broad unavailability or suspected data integrity impact.

### Application target down

- Meaning/impact: fewer than three application targets are UP, so metrics coverage or a replica is unavailable.
- Expression/threshold: healthy target count `< 3`, `for: 2m`, severity `critical`.
- First diagnostics: `kubectl -n ip-country-api get servicemonitor,service,endpointslice,pod`; inspect target errors, Service labels, port `http`, path `/metrics`, and Pod readiness.
- Dashboard/mitigation: use `Application scrape targets` in `ip-country-api-overview`; restore the selector, endpoint, or failed Pod through the Helm-owned release.
- Escalation: escalate when application readiness is below 3/3 or target health does not recover after the workload is Ready.

### Application replicas unavailable

- Meaning/impact: available replicas are below desired replicas; request capacity and availability are reduced.
- Expression/threshold: available Deployment replicas below spec, `for: 5m`, severity `critical`.
- First diagnostics: `kubectl -n ip-country-api describe deployment ip-country-api-ip-country-api` and `kubectl -n ip-country-api get pod -o wide`; inspect scheduling, probes, resources, migration result, and events.
- Dashboard/mitigation: use `Ready versus desired replicas`; repair the failing release dependency or roll back to a known immutable digest.
- Escalation: escalate for sustained fewer than three Ready replicas or failed migration/rollout.

### Application high 5xx ratio

- Meaning/impact: more than 5% of HTTP requests return 5xx and users receive server errors.
- Expression/threshold: five-minute 5xx/request ratio `> 0.05` after at least 20 requests, `for: 5m`, severity `warning`.
- First diagnostics: inspect the dashboard by route/status, `kubectl -n ip-country-api logs deployment/ip-country-api-ip-country-api --since=15m`, and database/provider panels; keep logs sanitized.
- Dashboard/mitigation: use `Application HTTP 5xx ratio`; mitigate the identified dependency or release failure and verify the ratio returns below threshold.
- Escalation: escalate for increasing ratio, affected critical routes, or any replica/readiness loss.

### Application high latency

- Meaning/impact: p95 HTTP duration exceeds one second and users experience slow lookups.
- Expression/threshold: p95 `> 1s` with at least 20 requests in ten minutes, `for: 10m`, severity `warning`.
- First diagnostics: compare HTTP/provider/database histograms, route traffic, Pod/node CPU and memory, and database health.
- Dashboard/mitigation: use `Application HTTP P95 latency`; remove the dependency or capacity bottleneck before changing timeouts.
- Escalation: escalate when p95 stays above one second, requests time out, or errors rise.

### Application provider errors

- Meaning/impact: more than 5% of provider calls fail, so uncached lookups may fail.
- Expression/threshold: five-minute provider error/request ratio `> 0.05` after at least 10 calls, `for: 5m`, severity `warning`.
- First diagnostics: inspect provider result/error labels, outbound connectivity, response codes, rate limits, and sanitized logs; never print the token.
- Dashboard/mitigation: use `Provider error ratio`; restore outbound/provider health or reduce avoidable misses.
- Escalation: escalate when uncached user requests fail or the provider condition persists beyond its published incident window.

### Application database errors

- Meaning/impact: more than two database errors occur in five minutes and cache/readiness behavior may fail.
- Expression/threshold: five-minute error increase `> 2`, `for: 5m`, severity `warning`.
- First diagnostics: check readiness, CloudNativePG state, runtime-role permissions, connections, latency, and sanitized SQLSTATE classes.
- Dashboard/mitigation: use `Database error rate`; restore database connectivity/privileges while keeping runtime and migration identities separate.
- Escalation: escalate for readiness failure, write errors, or any PostgreSQL primary/synchronous-replica alert.

### Application cache hit ratio low

- Meaning/impact: fewer than 60% of successful lookups come from PostgreSQL cache, increasing provider dependency and latency.
- Expression/threshold: 15-minute database-source/success ratio `< 0.60` after at least 20 successful lookups, `for: 15m`, severity `info`.
- First diagnostics: compare hit/miss/source counts, TTL, database writes, and whether traffic intentionally uses unique addresses.
- Dashboard/mitigation: use `Application cache hit ratio`; correct cache persistence/expiry behavior or accept the signal when traffic is intentionally cold.
- Escalation: escalate only when low ratio is unexplained and also increases provider load, latency, or errors.

Stage idle traffic cannot fire ratio/latency alerts because every such expression has a minimum activity gate. `ApplicationTargetDown` inhibits derivative HTTP error, latency, provider, database, and cache alerts only for the same application component and Namespace.

## Dashboards

The repository provides one authoritative 24-column Grafana dashboard source:
`application-overview.json`, with stable UID `ip-country-api-overview`. It covers golden signals,
traffic, errors, latency, lookup/cache behavior, dependencies, runtime resources, and release
metadata without fixed Pod names or Pod IPs.

Dashboard JSON is stored under [`../deploy/monitoring/dashboards/`](../deploy/monitoring/dashboards/) and validated during `build_validate`.

## Discovery and ownership

The metrics flow is:

```text
application /metrics
→ Kubernetes Service
→ optional Helm-managed ServiceMonitor
→ Prometheus Operator
→ Prometheus
```

`APP_MONITORING_ENABLED` controls ServiceMonitor creation and supplies the path and interval through
`APP_METRICS_PATH` and `APP_METRICS_INTERVAL`. Target discovery is declarative; no manual
Prometheus UI configuration or per-application Ansible scrape entry is required. Prometheus and
Alertmanager remain private ClusterIP services, while Grafana is the externally reachable
visualization layer.

The app project owns application metrics, dashboard JSON, recording rules, and alert rules. When `APP_PROMETHEUS_RULE_ENABLED=true`, the temporary runtime values carry the JSON `groups` array to the generic Chart, which creates one PrometheusRule in the application namespace. Platform, K3s, node, etcd, and PostgreSQL alerts remain infrastructure-owned.

When `APP_DASHBOARD_ENABLED=true`, the runtime values carry the repository dashboard JSON document to one labeled ConfigMap in the application namespace. `GRAFANA_FOLDER` supplies its folder annotation, and the infrastructure-managed cross-Namespace Grafana sidecar discovers it. ConfigMap provisioning is authoritative; the Pipeline never calls the Grafana API.

The infrastructures project owns Prometheus Operator, cross-namespace ServiceMonitor and PrometheusRule discovery, the Grafana dashboard sidecar, Alertmanager, retention, and platform monitoring. Application metrics and resources become visible only after a protected application release deploys them.
