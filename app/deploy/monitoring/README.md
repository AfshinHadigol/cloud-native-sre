# Application monitoring sources

This directory contains the observability definitions owned by IP Country API.

## Dashboards

`dashboards/` contains the single authoritative Grafana application overview. Its stable UID is `ip-country-api-overview`; its 22 panels cover golden signals, request/error breakdowns, HTTP percentiles, cache and lookup behavior, provider/database dependencies, Pod readiness/restarts/resources/network, and build/release metadata.

## Prometheus rules

`prometheus-rules/application-rules.json` contains:

- recording rules for request rate, error ratios, cache efficiency, dependency behavior, latency, availability SLI, and availability burn rate;
- operational alerts for availability, HTTP errors, latency, database errors, and provider errors;
- fast and sustained availability SLO burn alerts.

These files are source definitions. [`../scripts/validate-monitoring.py`](../scripts/validate-monitoring.py) checks dashboard JSON, rule structure, application ownership, and required rule names during `build_validate`.

## Deployment handoff

The runtime renderer embeds these source files only when their GitLab switches are enabled. Prometheus groups are passed as `monitoring.prometheusRule.groups`, and the dashboard is passed as `monitoring.dashboard.json`. The infrastructure-owned generic Chart creates the optional ServiceMonitor, one PrometheusRule, and one labeled dashboard ConfigMap in the application namespace.

Prometheus Operator performs cross-namespace discovery, and the Grafana sidecar discovers the ConfigMap using its label and the `GRAFANA_FOLDER`-derived annotation. The application Pipeline neither edits Prometheus scrape configuration nor writes to the Grafana API. Platform dashboards and alerts remain outside this directory.

See [Application observability](../../docs/observability.md) for metric names, alert intent, and ownership boundaries.
