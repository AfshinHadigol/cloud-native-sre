# Monitoring foundation

The `monitoring` namespace contains kube-prometheus-stack `85.0.1`, installed by the K3s Helm Controller. Prometheus and Alertmanager are private ClusterIP services. Grafana is authenticated and exposed only through NodePort `30300`.

Prometheus retains seven days with a 15-GiB local-path PVC. Grafana and Alertmanager each use a 2-GiB local-path PVC. Embedded-etcd metrics are discovered from the Terraform inventory through an internal Service, EndpointSlice, and ServiceMonitor.

The declarative values keep upstream image names and pinned tags while using `m.daocloud.io` as the reachable registry proxy for Quay and Kubernetes Registry artifacts.

Dashboard JSON in `dashboards/` is authoritative for the platform catalog. The Grafana sidecar watches all Namespaces, selects only ConfigMaps labeled `grafana_dashboard=1`, and uses the `grafana_folder` annotation to place platform and application-owned dashboards in real folders. Its Kubernetes access is limited to `get`, `list`, and `watch`; source ConfigMaps stay in their owning Namespaces and no Grafana API write provisions them. `alerts/` documents the alert catalog and `runbooks/` contains actionable response procedures.

Alert evaluation, internal routing, and inhibition are active. No external notification transport is configured.
