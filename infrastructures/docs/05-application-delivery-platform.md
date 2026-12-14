# Application delivery platform

All administrative commands run from the infrastructure repository root on Controller. The delivery platform owns namespace-scoped deployment permissions, registry and database handoffs, and monitoring discovery. The application release owns its Deployment, migration Job, immutable image digest, ServiceMonitor, PrometheusRule, and dashboard ConfigMap.

## Generic Chart

The reusable source is `platform/helm/generic-application`. Chart `generic-application` version `0.1.3` is published at:

```text
oci://registry.example:5050/portfolio/charts/generic-application
```

The package SHA-256 is `07cfb452d0067d7d7e90af0164298c471e336d9fcb1401ef0b67e9c8277cb135`. Pull verification uses a project deploy token with only `read_registry` and requires exact version `0.1.3`.

Liveness and readiness probes accept application-supplied HTTP headers. The transport still
targets the Pod IP, while a configured `Host` header gives Host-validating applications a
stable identity without embedding Pod or public addresses in the reusable Chart.

Validation commands are:

```bash
make helm-lint
make helm-template
make helm-test
make helm-package
make helm-verify-published
```

An immutable SHA-256 image digest is mandatory. The Chart supports ClusterIP, NodePort, and LoadBalancer, and rejects an out-of-range or misplaced NodePort. Defaults enforce non-root execution, RuntimeDefault seccomp, a read-only root filesystem, dropped capabilities, disabled privilege escalation, and disabled ServiceAccount token automount.

## Namespace provisioning

The manual command is:

```bash
make app-delivery-provision
```

It reconciles only these delivery resources:

- Namespace `ip-country-api`
- ServiceAccount `gitlab-app-deployer`
- token Secret `gitlab-app-deployer-token`
- Role `gitlab-app-deployer`
- RoleBinding `gitlab-app-deployer`
- Registry Secret `gitlab-registry-pull`
- restricted kubeconfig `.runtime/stage/app-deployer-kubeconfig`

The runtime ServiceAccount rendered by the Chart is independent from the GitLab deployer. The deployer can manage Helm-owned resources only inside `ip-country-api`; it cannot create Namespaces or cluster RBAC and cannot read or write Monitoring, Database, CloudNativePG, node, storage, Terraform, or cloud resources.

The restricted kubeconfig has mode `0600`, uses context `application-delivery`, defaults to `ip-country-api`, and contains no administrative certificate or key. It is prepared for a protected GitLab File variable named `KUBE_CONFIG`; no GitLab CI/CD variable is configured by this repository.

## Registry pull

Set controller environment variables before provisioning delivery. Use `SRE_APP_REGISTRY` for the registry host and port, `SRE_APP_REGISTRY_PROJECT` for the GitLab image project path, `SRE_GITLAB_URL` for the HTTPS GitLab base URL and `SRE_GITLAB_CA_SOURCE` for its CA file. Pass `HELM_REGISTRY`, `HELM_CHART_NAMESPACE` and `GITLAB_CA_SOURCE` to Make for OCI chart publication. The hostname examples below are placeholders.


`ip-country-api/gitlab-registry-pull` is type `kubernetes.io/dockerconfigjson` and uses a project deploy token for `portfolio/ip-country-api` with only `read_registry`. Authentication is verified through the Registry JWT flow with repository pull scope. No image is created or pulled when the app Registry has no image.

The private Registry CA is installed in the operating-system trust store on all three K3s nodes. K3s is restarted only when that CA changes, all nodes must return Ready, and each node must validate the Registry certificate before an application release can pull an image.

The Chart Registry reader is a distinct infrastructures-project deploy token with only `read_registry`. Recoverable Base64 fields are stored in `.runtime/stage/secrets.env`; decoded material is under ignored `.runtime/stage/app-delivery/` with mode `0600`. Credential values are not displayed.

## Database Secret handoff

The explicit command is:

```bash
make app-database-secrets-publish
```

It copies only approved runtime and migration data:

- `database/ip-country-db-runtime` → `ip-country-api/ip-country-database`
- `database/ip-country-db-migration` → `ip-country-api/ip-country-database-migration`

The target Secrets are `kubernetes.io/basic-auth`, preserve the expected eight keys, and remain stable across reruns. Runtime and migration usernames are verified against their dedicated roles and remain distinct. Owner and superuser credentials are not published.

The consuming values use:

```yaml
envFrom:
  existingSecrets:
    - ip-country-database
migration:
  enabled: true
  command: [alembic, upgrade, head]
  envFrom:
    existingSecrets:
      - ip-country-database-migration
```

## Monitoring handoff

The live Prometheus selectors accept ServiceMonitors and PrometheusRules across Namespaces. The Chart ServiceMonitor selects the rendered Service labels and named port `http`, and uses `/metrics` without a Prometheus address or Pod/node IP. The PrometheusRule contains only application-supplied groups.

Stage runs three application replicas and uses the owner-approved `TRUSTED_HOSTS=*` policy so Prometheus Pod-target scrapes, including Pod-IP Host headers, are accepted. This exception is Stage-only. A production environment must replace the wildcard with an explicit DNS allow-list while retaining `TrustedHostMiddleware`.

The live Grafana sidecar watches all Namespaces for the label `grafana_dashboard=1`. Folder paths are derived from the `grafana_folder` annotation, so the application dashboard ConfigMap remains owned by `ip-country-api` and requires no Grafana API provisioning write. The sidecar has only `get`, `list`, and `watch` access to dashboard sources. UID `ip-country-api-overview` is loaded into `08 — Applications` from the application repository.

To add another application, define metrics with bounded labels, enable the generic Chart ServiceMonitor and PrometheusRule inputs, store dashboard JSON and alert/runbook sources in that application's Git repository, and select a Grafana folder through `grafana_folder`. The cross-Namespace selectors and sidecar discover the resulting resources; operators do not add targets or dashboards through Prometheus or Grafana UI writes.

## Verification boundaries

`make app-delivery-verify` checks representative allowed and denied permissions and lists only resource metadata. Both provisioning and database publication are excluded from `site.yml`, `postgresql.yml`, and `monitoring.yml`.
