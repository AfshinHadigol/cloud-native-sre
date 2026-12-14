# Generic application Chart

`generic-application` is a reusable Helm application Chart for HTTP services. Version `0.1.3` renders Deployments, a named `http` Service, a token-free runtime ServiceAccount, optional application configuration Secret, optional migration Job, optional ServiceMonitor, optional PrometheusRule, and an optional Grafana dashboard ConfigMap.

## Immutable workload contract

`application.name`, `image.repository`, and `image.digest` are mandatory. The digest must match `sha256:<64 hexadecimal characters>` and the workload always renders `<repository>@<digest>`. `image.tag` is metadata only. A mutable tag cannot replace the digest, and `latest` is never rendered.

Supported Service types are ClusterIP, NodePort, and LoadBalancer. A NodePort is accepted only for type NodePort and only in the Kubernetes range `30000–32767`. The Service port is always named `http`; ServiceMonitor endpoints select that name.

HTTP liveness and readiness probes accept reusable `httpHeaders` arrays. Consumers can set
a stable HTTP `Host` independently of the Pod IP used as the transport destination. Headers
are empty by default; the consuming application owns its explicit trusted-host policy.

## Secret and migration contract

`envFrom.existingSecrets` references runtime database credentials without copying them into Chart values. `migration.envFrom.existingSecrets` is independent and is the migration Job's only Secret source. `runtimeSecret.create=true` creates an optional application-configuration Secret for the Deployment only and does not merge database credentials into it.

The migration Job uses the same immutable image, a deterministic name, the configured command, bounded retries and diagnostics, and Helm `pre-install,pre-upgrade` hook behavior. It uses `migration.serviceAccountName` (default: the pre-existing `default` ServiceAccount) because pre-install hooks execute before the release-owned runtime ServiceAccount is created; the Pod still sets `automountServiceAccountToken: false`. Helm waits for hook completion and fails the release when migration fails. The default command is empty and migration is disabled.

## Security and identities

Pods run as a fixed non-root UID/GID with RuntimeDefault seccomp, a read-only root filesystem, no privilege escalation, and all Linux capabilities dropped. ServiceAccount token automount is disabled. Host network, host PID, host IPC, and privileged containers are not enabled.

The Chart runtime ServiceAccount belongs to the workload. `gitlab-app-deployer` is a separate namespace-scoped delivery identity and is never assigned to application Pods.

## Monitoring contract

Monitoring templates are disabled by default. Enabling ServiceMonitor or PrometheusRule requires the corresponding `monitoring.coreos.com/v1` API at render time. The ServiceMonitor selects the Chart Service and `/metrics` through port `http`. PrometheusRule groups are supplied by the consuming application and cannot be empty when enabled.

Dashboard ConfigMaps use the live sidecar contract `grafana_dashboard=1` and `grafana_folder`. The template performs no Grafana API write. Dashboard creation is disabled by default and enabled explicitly by the consuming release.

## Validation

```bash
make helm-lint
make helm-template
make helm-test
make helm-package
make helm-verify-published
```

The test suite covers ClusterIP, NodePort `30080`, existing runtime and migration Secrets, monitoring enabled/disabled, CRD guards, invalid digest, invalid NodePort, missing name, immutable image references, duplicate resources, sidecar metadata, Secret-output scanning, and the complete non-applied handoff render.
