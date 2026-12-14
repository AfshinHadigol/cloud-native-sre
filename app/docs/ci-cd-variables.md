# GitLab CI/CD variables

Deployment configuration is stored in GitLab CI/CD variables rather than repository files. Use the exact deployment environment name for environment-scoped entries. Protected variables are available only to protected release refs.

| Variable | Purpose | GitLab type | Secret class | Protected | Masked | Environment scope | Example format |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `DEPLOY_ENVIRONMENT` | GitLab environment and resource-group name | Variable | Non-secret | Yes | No | `production` | `production` |
| `KUBE_NAMESPACE` | Existing application namespace | Variable | Non-secret | Yes | No | `production` | `app-namespace` |
| `HELM_RELEASE` | Helm release name | Variable | Non-secret | Yes | No | Deployment environment | `ip-country-api` |
| `APP_NAME` | Application and Kubernetes label name | Variable | Non-secret | Yes | No | Deployment environment | `ip-country-api` |
| `APP_PUBLIC_URL` | GitLab environment URL | Variable | Non-secret | Yes | No | Deployment environment | `https://app.example` |
| `APP_NODE_URLS` | Comma-separated base URLs used for verification | Variable | Non-secret | Yes | No | Deployment environment | `https://node.example:<node-port>[,...]` |
| `APP_REPLICA_COUNT` | Expected replica count | Variable | Non-secret | Yes | No | Deployment environment | `2` |
| `APP_CONTAINER_PORT` | FastAPI container port | Variable | Non-secret | Yes | No | Deployment environment | `8080` |
| `APP_SERVICE_PORT` | Kubernetes Service port | Variable | Non-secret | Yes | No | Deployment environment | `80` |
| `APP_SERVICE_TYPE` | Kubernetes Service type | Variable | Non-secret | Yes | No | Deployment environment | `NodePort` |
| `APP_NODE_PORT` | NodePort when the Service type is `NodePort`; empty otherwise | Variable | Non-secret | Yes | No | Deployment environment | `<node-port>` |
| `IMAGE_PULL_SECRET` | Name of the Kubernetes Registry pull Secret | Variable | Non-secret | Yes | No | Deployment environment | `registry-pull` |
| `RUNTIME_DATABASE_SECRET` | Existing runtime database Secret imported by the Deployment | Variable | Non-secret | Yes | No | `production` | `ip-country-database` |
| `MIGRATION_DATABASE_SECRET` | Existing migration database Secret imported by the Alembic Job | Variable | Non-secret | Yes | No | `production` | `ip-country-database-migration` |
| `HELM_CHART_REF` | OCI reference for the generic Helm Chart | Variable | Non-secret | Yes | No | Deployment environment | `oci://registry.example/group/infrastructures/generic-application` |
| `HELM_CHART_VERSION` | Exact immutable Chart version | Variable | Non-secret | Yes | No | Deployment environment | `1.2.3` |
| `HELM_REGISTRY` | Helm OCI Registry hostname | Variable | Non-secret | Yes | No | Deployment environment | `registry.example` |
| `GEOIP_PROVIDER` | Runtime GeoIP provider selection | Variable | Non-secret | Yes | No | Deployment environment | `ipinfo` |
| `TRUSTED_HOSTS` | Runtime HTTP Host policy; Stage uses the sole value `*` | Variable | Non-secret | Yes | No | `production` | `*` |
| `APP_MONITORING_ENABLED` | Enables the Helm-managed ServiceMonitor | Variable | Non-secret | Yes | No | Deployment environment | `true` or `false` |
| `APP_METRICS_PATH` | ServiceMonitor scrape path | Variable | Non-secret | Yes | No | Deployment environment | `/metrics` |
| `APP_METRICS_INTERVAL` | ServiceMonitor scrape interval | Variable | Non-secret | Yes | No | Deployment environment | `30s` |
| `APP_PROMETHEUS_RULE_ENABLED` | Enables the application PrometheusRule handoff | Variable | Non-secret | Yes | No | Deployment environment | `true` or `false` |
| `APP_DASHBOARD_ENABLED` | Enables the dashboard ConfigMap handoff | Variable | Non-secret | Yes | No | Deployment environment | `true` or `false` |
| `GRAFANA_FOLDER` | Folder annotation applied to the dashboard ConfigMap | Variable | Non-secret | Yes | No | Deployment environment | `<grafana-folder>` |
| `APP_LOOKUP_TEST_IP` | Public IP used for post-deployment lookup and cache verification | Variable | Non-secret | Yes | No | Deployment environment | `<public-test-ip>` |
| `IPINFO_TOKEN` | IPinfo provider credential | Variable | Credential | Yes | Yes | Deployment environment | `<masked-provider-token>` |
| `HELM_REGISTRY_USER` | Read-only Chart Registry user | Variable | Credential | Yes | Yes | Deployment environment | `<masked-registry-user>` |
| `HELM_REGISTRY_PASSWORD` | Read-only Chart Registry password or token | Variable | Credential | Yes | Yes | Deployment environment | `<masked-registry-token>` |
| `KUBE_CONFIG` | Restricted namespace-scoped kubeconfig | File | Credential | Yes | No | Deployment environment | `<File: kubeconfig YAML>` |

`KUBE_CONFIG` carries the Kubernetes API address and restricted deployer credential. GitLab writes the File variable to a temporary path, and the job exports that path as `KUBECONFIG`. Do not use an administrator kubeconfig.

The normal production path does not define `DATABASE_URL` in GitLab. Kubernetes supplies that key from `RUNTIME_DATABASE_SECRET` to the Deployment and from `MIGRATION_DATABASE_SECRET` to the migration Job. The renderer rejects identical database Secret names and never copies a database password into generated values or the application configuration Secret.

`APP_NODE_PORT` is required only when `APP_SERVICE_TYPE=NodePort`. The runtime renderer rejects a NodePort value for other Service types. `APP_NODE_URLS` may contain any number of endpoints; verification iterates the comma-separated entries without assuming the cluster node count.

`TRUSTED_HOSTS` supports either normalized hostnames/IP addresses or the exact sole value `*`.
The wildcard is authorized only for Stage so Pod-target Prometheus scrapes retain their natural
Host header. Mixed wildcard/list values, URL schemes, ports, credentials, and empty entries are
rejected. Production derives an explicit list from Service and public DNS identities. Kubernetes
probes use `Host: localhost`; normal NodePort verification uses each URL's natural Host.

The three monitoring switches are independent. `APP_MONITORING_ENABLED` controls ServiceMonitor creation, `APP_PROMETHEUS_RULE_ENABLED` controls the application PrometheusRule, and `APP_DASHBOARD_ENABLED` controls the labeled dashboard ConfigMap. `GRAFANA_FOLDER` supplies the folder annotation; no folder name is hard-coded.

## GitLab predefined Registry variables

GitLab supplies `CI_REGISTRY`, `CI_REGISTRY_IMAGE`, `CI_REGISTRY_USER`, and `CI_REGISTRY_PASSWORD` to release jobs. They are not project variables and must not be copied into the repository. `CI_REGISTRY_PASSWORD` is job-scoped and distinct from the Kubernetes pull Secret named by `IMAGE_PULL_SECRET`.

## Disposable CI database variables

`CI_TEST_POSTGRES_DB`, `CI_TEST_POSTGRES_USER`, and `CI_TEST_POSTGRES_PASSWORD` configure the PostgreSQL service container created for `build_validate`. These values contain only test data, exist only for the job, and have no relationship to either production database Secret.

A placeholder-only dotenv-style inventory is available at [`../deploy/gitlab-variables.env.example`](../deploy/gitlab-variables.env.example).
