# Dashboard source audit

Git owns 19 dashboards: 16 platform, two PostgreSQL, and one application dashboard. All 19 are retained because each has a distinct operational purpose. Every dashboard was rebuilt or normalized to the 24-column layout standard; no dashboard was removed. The datasource UID is `prometheus` everywhere, all UIDs/titles are unique, and application variable `$namespace` is the sole dashboard variable.

Live validation evaluated all 143 expressions: 88 platform and 25 PostgreSQL expressions returned live data or legitimate zero with no empty result; the 30 application expressions produced 8 live-data results, 11 legitimate zeros, and 11 explicitly documented optional-inactive empty results during idle Stage traffic. There were zero unexplained empties, parse/evaluation errors, NaN/Inf values, hard-coded IPs, fixed Pod names, or stale labels.

| Folder | Source | Title / UID | Purpose | Panels / variables / PromQL | Empty | Duplicate decision | Result |
| --- | --- | --- | --- | ---: | ---: | --- | --- |
| 00 — SRE Overview | `platform/monitoring/dashboards/k3s-reliability-capacity.json` | Stage SRE Overview / `k3s-reliability` | Ten system health and capacity risks at a glance | 16 / 0 / 16 | 0 | Unique cross-domain summary | Rebuild/retain |
| 01 — Kubernetes | `platform/monitoring/dashboards/k3s-cluster-overview.json` | K3s Cluster Overview / `k3s-cluster` | Cluster readiness, workloads, resources, storage, DNS, and alerts | 14 / 0 / 14 | 0 | Unique Kubernetes overview | Rebuild/retain |
| 01 — Kubernetes | `platform/monitoring/dashboards/kubernetes-api-server.json` | Kubernetes API Server / `k8s-apiserver` | API traffic, errors, latency, and target health | 4 / 0 / 4 | 0 | Unique API detail | Rebuild/retain |
| 01 — Kubernetes | `platform/monitoring/dashboards/kubernetes-workload-reliability.json` | Kubernetes Workload Reliability / `k8s-workloads` | Deployment, StatefulSet, Pod phase, and restart reliability | 5 / 0 / 5 | 0 | Unique workload detail | Rebuild/retain |
| 01 — Kubernetes | `platform/monitoring/dashboards/kubernetes-namespace-resources.json` | Kubernetes Namespace Resources / `k8s-namespaces` | Namespace Pod, CPU, and memory allocation | 3 / 0 / 3 | 0 | Unique namespace comparison | Rebuild/retain |
| 02 — Nodes | `platform/monitoring/dashboards/node-exporter-nodes.json` | Node Exporter — Nodes / `node-nodes` | Per-node CPU, memory, load, filesystem, and network detail | 8 / 0 / 9 | 0 | Unique node inventory | Rebuild/retain |
| 02 — Nodes | `platform/monitoring/dashboards/node-exporter-use-cluster.json` | Node Exporter — USE Method — Cluster / `node-use-cluster` | Cluster utilization, saturation, and errors | 3 / 0 / 3 | 0 | Unique cluster USE rollup | Rebuild/retain |
| 02 — Nodes | `platform/monitoring/dashboards/node-exporter-use-node.json` | Node Exporter — USE Method — Node / `node-use-node` | Per-node USE comparison | 3 / 0 / 3 | 0 | Unique per-node USE view | Rebuild/retain |
| 03 — Control Plane & etcd | `platform/monitoring/dashboards/etcd.json` | etcd / `etcd-cluster` | Members, leader, fsync latency, and database size | 4 / 0 / 4 | 0 | Unique datastore detail | Rebuild/retain |
| 03 — Control Plane & etcd | `platform/monitoring/dashboards/k3s-control-plane-health.json` | K3s Control Plane Health / `k3s-control-plane` | Control-plane nodes, API health, and etcd quorum | 3 / 0 / 3 | 0 | Unique control-plane summary | Rebuild/retain |
| 04 — Networking & DNS | `platform/monitoring/dashboards/coredns.json` | CoreDNS / `coredns-k3s` | DNS traffic, response codes, latency, and target health | 4 / 0 / 4 | 0 | Unique DNS detail | Rebuild/retain |
| 04 — Networking & DNS | `platform/monitoring/dashboards/kubernetes-networking.json` | Kubernetes Networking / `k8s-network` | Pod traffic and node-interface errors | 3 / 0 / 3 | 0 | Unique workload network view | Rebuild/retain |
| 05 — Storage | `platform/monitoring/dashboards/kubernetes-persistent-volumes.json` | Kubernetes Persistent Volumes / `k8s-pv` | PVC phase, capacity, utilization, and Prometheus storage | 4 / 0 / 4 | 0 | Unique storage detail | Rebuild/retain |
| 06 — Monitoring Stack | `platform/monitoring/dashboards/prometheus-overview.json` | Prometheus Overview / `prometheus-overview` | Targets, ingestion, scrape latency, rules, and TSDB series | 7 / 0 / 7 | 0 | Unique Prometheus detail | Rebuild/retain |
| 06 — Monitoring Stack | `platform/monitoring/dashboards/alertmanager-overview.json` | Alertmanager Overview / `alertmanager-overview` | Alertmanager health, active alerts, and notification errors | 3 / 0 / 3 | 0 | Unique Alertmanager detail | Rebuild/retain |
| 06 — Monitoring Stack | `platform/monitoring/dashboards/grafana-overview.json` | Grafana Overview / `grafana-overview` | Grafana build identity and HTTP health | 3 / 0 / 3 | 0 | Unique Grafana detail | Rebuild/retain |
| 07 — PostgreSQL | `platform/postgresql/dashboards/cloudnativepg-cluster-overview.json` | CloudNativePG — Cluster Overview / `cnpg-cluster-overview` | Instances, primary, replication, operator, and PVC health | 11 / 0 / 11 | 0 | Unique PostgreSQL HA view | Rebuild/retain |
| 07 — PostgreSQL | `platform/postgresql/dashboards/postgresql-performance-capacity.json` | PostgreSQL — Performance and Capacity / `postgresql-capacity` | Connections, transactions, locks, WAL, cache, and storage | 14 / 0 / 14 | 0 | Unique database capacity view | Rebuild/retain |
| 08 — Applications | app repository `deploy/monitoring/dashboards/application-overview.json` | IP Country API — Application Overview / `ip-country-api-overview` | Golden signals, HTTP, cache, dependencies, runtime, and release identity | 22 / 1 / 30 | 11 legitimate optional / 0 unexplained | Unique application view | Rebuild/retain |

## Presentation corrections

- Layout: all panels fit within 24 columns without overlap. Stat rows use widths 4 or 6; time series use widths 8, 12, or 24 based on series density; rows consume full width.
- Titles and legends: ambiguous single-word titles and generic `Value` legends were replaced with aggregation-aware operational names and bounded label templates.
- Units: ratios and utilization use percent units, latencies use seconds, traffic uses requests/second or operations/second, storage uses bytes, timestamps use date/time, uptime uses duration, and counts use integer presentation.
- Thresholds: healthy state is green; warning/critical boundaries use the displayed unit and documented alert semantics. Maximum-node values are used where an average could hide one saturated node.
- Folder ownership: folder names are flat display names. ConfigMap/sidecar provisioning remains authoritative; Grafana API access is read-only validation only.
