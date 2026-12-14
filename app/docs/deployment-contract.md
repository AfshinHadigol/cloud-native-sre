# Deployment contract

## Ownership boundary

| App project | Infrastructures project |
| --- | --- |
| Application source and tests | Ready K3s cluster |
| Alembic schema definitions | PostgreSQL service and connection handoff |
| Container image construction | Namespace and restricted deploy identity |
| Application runtime settings | Kubernetes image-pull access |
| Generic Chart values contract | Generic Helm Chart publication |
| Application monitoring sources | Platform monitoring and cluster operations |

The active `generic-application` Chart belongs to `portfolio/infrastructures`. This repository contains only its application-side values contract, not an active Chart implementation. The app selects the Chart with `HELM_CHART_REF` and `HELM_CHART_VERSION`; the deploy job requires an OCI reference ending in `/generic-application`, requires Chart name `generic-application`, rejects a missing Chart, a metadata mismatch, and `latest`, and has no fallback reference.

## Generic Chart values

[`../deploy/chart-values-contract.yaml`](../deploy/chart-values-contract.yaml) documents the values shape expected by the application:

- application name;
- image repository, immutable digest, informational release tag, and pull policy;
- replica count;
- container port;
- Service type, port, target port, and optional NodePort;
- image pull Secret name;
- application configuration Secret name and string data containing `GEOIP_PROVIDER`, `IPINFO_TOKEN`, and `TRUSTED_HOSTS`;
- existing runtime database Secret under `envFrom.existingSecrets`;
- enabled Alembic migration command and a separate existing migration database Secret;
- a dedicated runtime ServiceAccount with API-token automount disabled;
- liveness and readiness paths with an explicit `Host: localhost` HTTP header;
- independent ServiceMonitor, PrometheusRule, and dashboard ConfigMap switches;
- ServiceMonitor path, port, interval, and scrape timeout;
- application Prometheus rule groups and one dashboard JSON document for Chart handoff;
- resource settings;
- Pod anti-affinity;
- release tag, source commit, and Pipeline ID metadata.

The generic Chart labels the Deployment, Pods, and Service with `app.kubernetes.io/name=<application.name>`. It copies release metadata to Deployment annotations:

- `delivery.platform/source-commit`;
- `delivery.platform/release-tag`;
- `delivery.platform/pipeline-id`.

The same application label identifies the optional ServiceMonitor and PrometheusRule in the application namespace. The Chart creates one dashboard ConfigMap labeled `grafana_dashboard=1`, stores `monitoring.dashboard.json` as `dashboard.json`, and writes `monitoring.dashboard.folder` to the `grafana_folder` annotation. Prometheus Operator discovery and the Grafana sidecar consume these resources; the app does not write their APIs directly.

`ClusterIP`, `NodePort`, and `LoadBalancer` are supported Service modes. `APP_NODE_PORT` is mandatory only for `NodePort` and forbidden for the other modes.

## Runtime values boundary

[`../deploy/scripts/render-runtime-values.py`](../deploy/scripts/render-runtime-values.py) reads environment-scoped GitLab variables, validates required strings, integer ranges, Service type, and conditional NodePort behavior, then writes JSON-compatible Helm values to a caller-selected file.

The output contains the provider token, so the deploy job creates it under `.runtime/` with mode `0600`. It contains no database password or GitLab-supplied `DATABASE_URL`. Enabled Prometheus groups and the single dashboard JSON source are embedded in that temporary file. The file is never uploaded as an artifact and is deleted both by the job trap and `after_script`.

The renderer validates `TRUSTED_HOSTS` as either a comma-separated explicit list or the exact sole
value `*`. Stage uses wildcard mode so natural Pod-IP Prometheus scrape Hosts and NodePort Hosts
are accepted while `TrustedHostMiddleware` remains installed. Mixed wildcard/list values, empty
entries, ports, and malformed names are rejected. The migration Job does not receive this policy.
Both HTTP probes still connect to the Pod transport address while sending `Host: localhost`.
Production must use explicit Service and public DNS names instead of the Stage wildcard.

## Identity boundary

The infrastructures project supplies the existing namespace, restricted deployer ServiceAccount, Role, RoleBinding, kubeconfig, Registry pull Secret, distinct runtime and migration database Secrets, and generic Chart. The deploy job uses that namespace-scoped identity and rejects cluster-admin access. This repository creates no deployment RBAC and never queries platform namespaces.

The application Deployment imports `ip-country-database`; the Alembic hook Job imports `ip-country-database-migration`. Neither identity is substituted for the other. The generated application configuration Secret contains no database field and is safe to share with both workloads.

The migration Job passes only its database Secret to Alembic. Alembic reads and validates
`DATABASE_URL` through a database-only configuration module; it does not initialize complete
runtime settings and does not require IPinfo configuration. The application Deployment loads
the runtime database Secret and provider configuration Secret, then initializes complete
runtime settings. The running API therefore requires its provider token while migrations do
not.

The Pod runtime ServiceAccount is separate from the CI/CD deployer. The generic Chart creates it from `serviceAccount.create=true` and `serviceAccount.name=""`, with `automountServiceAccountToken=false`. It grants no deployment authority.

## Deployment sequence

```text
pull exact Chart version
└── verify Chart metadata
    └── render temporary mode-0600 values
        └── helm upgrade --install
            └── Alembic migration Job
                └── rolling Deployment
                    └── wait for Jobs and replicas
                        └── verify release and endpoints
                            └── delete temporary values
```

Helm receives the namespace, runtime values, immutable image repository/digest, release tag, atomic rollback, failed-resource cleanup, Job waiting, history limit, and timeout. Kubernetes always receives the digest-qualified image reference.

## Verification contract

[`../deploy/scripts/verify-deployment.sh`](../deploy/scripts/verify-deployment.sh) stays within the application namespace and verifies:

- Helm release status;
- available Deployment replicas;
- digest-qualified container image;
- source-commit, release-tag, and Pipeline-ID Deployment annotations;
- runtime/migration database Secret separation and no active or failed migration Job;
- ServiceAccount-token automount disabled, non-root execution, and read-only root filesystems;
- Ready Pod count and anti-affinity placement;
- exact liveness/readiness paths and the stable `Host: localhost` probe header;
- Service type and conditional NodePort;
- optional ServiceMonitor scrape settings;
- optional PrometheusRule groups;
- optional labeled dashboard ConfigMap and Grafana folder annotation;
- liveness and readiness on every configured node URL;
- HTTP 400 for an explicitly untrusted Host;
- a cached lookup using `APP_LOOKUP_TEST_IP`.

The first deployment can run after the [GitLab variable contract](ci-cd-variables.md) is configured and the infrastructures project supplies the platform prerequisites.
