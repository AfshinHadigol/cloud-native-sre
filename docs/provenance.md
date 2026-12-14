# Provenance and attribution

Afshin Hadigol maintains this standalone portfolio. It grew from a research and engineering assessment. The repository illustrates the design and validation documented in [Validation evidence](validation.md).

The owner-authorized portfolio material is distributed under [Apache License 2.0](../LICENSE). See [NOTICE](../NOTICE) for project attribution. Any existing third-party terms and notices continue to apply to their respective materials.

| Component | Role and attribution |
| --- | --- |
| ArvanCloud | Cloud provider and Terraform provider dependency. [Provider registry](https://terraform.arvancloud.ir/) |
| FastAPI, IPinfo and PostgreSQL | Application framework, optional upstream lookup provider and database. [FastAPI](https://fastapi.tiangolo.com/) · [IPinfo](https://ipinfo.io/) · [PostgreSQL](https://www.postgresql.org/) |
| K3s and CloudNativePG | Kubernetes distribution and PostgreSQL operator. [K3s](https://github.com/k3s-io/k3s) · [CloudNativePG](https://github.com/cloudnative-pg/cloudnative-pg) |
| Prometheus community, Grafana and Alertmanager | Monitoring stack, dashboards and alert routing. [kube-prometheus-stack](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack) · [Grafana](https://github.com/grafana/grafana) · [Alertmanager](https://github.com/prometheus/alertmanager) |

Referenced dependencies, charts and container images are obtained from their upstream distributors and retain their upstream terms. Review the origin of any adapted source, including dashboard definitions, and retain any applicable notices before releasing the package. The project makes no claim of affiliation with those providers.
