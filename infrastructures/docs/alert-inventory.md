# Alert inventory

The live Stage catalog contains 33 PrometheusRule resources, 156 alerting rules, and 142 unique alert names. The pinned kube-prometheus-stack owns 116 unique upstream alert names. Git-owned custom sources add eight platform, eleven PostgreSQL, and seven application alerts. All 26 custom expressions load exactly once, evaluate without error or NaN/Inf, and are inactive in the healthy state; Watchdog is the only firing alert.

Every custom alert carries `team=sre`, `environment=stage`, `severity`, `component`, applicable `namespace`, `service`, and `cluster`, plus summary, description, runbook URL, dashboard UID, and panel. Full response procedures are in the linked runbooks.

## Platform custom alerts

Source: `ansible/roles/monitoring_stack/templates/platform-alerts.yaml.j2`. No retained rule duplicates the pinned upstream catalog.

| Alert | Expression semantics | Threshold / for / severity | Dashboard / runbook | Built-in equivalent and decision |
| --- | --- | --- | --- | --- |
| `KubernetesAPIServerHigh5xx` | `sum(rate(apiserver_request_total{code=~"5.."}[5m])) / sum(rate(apiserver_request_total[5m]))` with 100-request gate | `>5%`, `5m`, warning | `k8s-apiserver` / [runbook](../platform/monitoring/runbooks/platform-alerts.md#kubernetesapiserverhigh5xx) | Upstream burn alert has different SLO semantics; retain Stage operational ratio |
| `KubernetesAPIServerHighLatency` | p99 non-`WATCH|CONNECT` request histogram with 100-request gate | `>1s`, `10m`, warning | `k8s-apiserver` / [runbook](../platform/monitoring/runbooks/platform-alerts.md#kubernetesapiserverhighlatency) | No equivalent threshold alert; retain |
| `CoreDNSErrorRatioHigh` | SERVFAIL+REFUSED rate / all DNS responses with 50-response gate | `>5%`, `5m`, warning | `coredns-k3s` / [runbook](../platform/monitoring/runbooks/platform-alerts.md#corednserrorratiohigh) | No upstream CoreDNS error-ratio rule; retain |
| `PrometheusStorageAlmostFull` | monitoring Prometheus PVC used/capacity | `>85%`, `15m`, warning | `k8s-pv` / [runbook](../platform/monitoring/runbooks/platform-alerts.md#prometheusstoragealmostfull) | Generic PVC rules predict filling; this binds the Stage Prometheus capacity contract; retain |
| `K3sEtcdMemberDown` | `up{job="k3s-etcd"} == 0` | down, `2m`, critical | `etcd-cluster` / [runbook](../platform/monitoring/runbooks/platform-alerts.md#k3setcdmemberdown) | K3s embedded-etcd targets are custom discovery; retain |
| `K3sEtcdNoLeader` | `sum(etcd_server_is_leader{job="k3s-etcd"}) < 1` | no leader, `1m`, critical | `etcd-cluster` / [runbook](../platform/monitoring/runbooks/platform-alerts.md#k3setcdnoleader) | No enabled upstream embedded-etcd rule; retain |
| `K3sEtcdHighFsyncDuration` | p99 five-minute WAL fsync histogram | `>100ms`, `10m`, warning | `etcd-cluster` / [runbook](../platform/monitoring/runbooks/platform-alerts.md#k3setcdhighfsyncduration) | No enabled upstream embedded-etcd rule; retain |
| `K3sEtcdDatabaseSizeHigh` | maximum embedded-etcd MVCC database bytes | `>1GiB`, `15m`, warning | `etcd-cluster` / [runbook](../platform/monitoring/runbooks/platform-alerts.md#k3setcddatabasesizehigh) | No enabled upstream embedded-etcd rule; retain |

## PostgreSQL custom alerts

Source: `platform/postgresql/alerts/postgresql-rules.yml`. The installed CloudNativePG Chart supplies metrics but no equivalent active Prometheus alert rules, so each retained rule covers a distinct Stage condition.

| Alert | Expression | Threshold / for / severity | Dashboard / runbook |
| --- | --- | --- | --- |
| `CloudNativePGClusterNotHealthy` | `min(cnpg_collector_up{namespace="database",pod=~"stage-postgresql-.*"}) < 1` | unhealthy, `5m`, critical | `cnpg-cluster-overview` / [runbook](../platform/postgresql/runbooks/postgresql-alerts.md#cloudnativepgclusternothealthy) |
| `CloudNativePGNoPrimary` | `count(cnpg_pg_replication_in_recovery{namespace="database",pod=~"stage-postgresql-.*"} == 0) < 1` | no primary, `1m`, critical | `cnpg-cluster-overview` / [runbook](../platform/postgresql/runbooks/postgresql-alerts.md#cloudnativepgnoprimary) |
| `CloudNativePGInstanceDown` | `up{namespace="database",pod=~"stage-postgresql-.*"} == 0` | down, `5m`, warning | `cnpg-cluster-overview` / [runbook](../platform/postgresql/runbooks/postgresql-alerts.md#cloudnativepginstancedown) |
| `CloudNativePGInsufficientReplicas` | `max(cnpg_pg_replication_streaming_replicas{namespace="database",pod=~"stage-postgresql-.*"}) < 2` | fewer than two, `5m`, warning | `cnpg-cluster-overview` / [runbook](../platform/postgresql/runbooks/postgresql-alerts.md#cloudnativepginsufficientreplicas) |
| `CloudNativePGReplicationLagHigh` | `max(cnpg_pg_replication_lag{namespace="database",pod=~"stage-postgresql-.*"}) > 30` | `>30s`, `10m`, warning | `cnpg-cluster-overview` / [runbook](../platform/postgresql/runbooks/postgresql-alerts.md#cloudnativepgreplicationlaghigh) |
| `CloudNativePGSynchronousReplicaUnavailable` | `sum(cnpg_synchronous_replication_replicas{namespace="database",sync_state=~"sync|quorum"}) < 1` | none, `2m`, critical | `cnpg-cluster-overview` / [runbook](../platform/postgresql/runbooks/postgresql-alerts.md#cloudnativepgsynchronousreplicaunavailable) |
| `PostgreSQLConnectionsHigh` | `sum(cnpg_backends_total) / max(cnpg_pg_settings_setting{name="max_connections"}) > 0.8` within Stage selectors | `>80%`, `10m`, warning | `postgresql-capacity` / [runbook](../platform/postgresql/runbooks/postgresql-alerts.md#postgresqlconnectionshigh) |
| `PostgreSQLDeadlocksDetected` | `sum(rate(cnpg_pg_stat_database_deadlocks{namespace="database"}[5m])) > 0` | non-zero rate, `5m`, warning | `postgresql-capacity` / [runbook](../platform/postgresql/runbooks/postgresql-alerts.md#postgresqldeadlocksdetected) |
| `PostgreSQLStorageAlmostFull` | max Stage PostgreSQL PVC used/capacity | `>85%`, `15m`, critical | `postgresql-capacity` / [runbook](../platform/postgresql/runbooks/postgresql-alerts.md#postgresqlstoragealmostfull) |
| `PostgreSQLWALRetentionHigh` | `max(cnpg_wal_retention_retained_bytes{namespace="database"}) > 1073741824` | `>1GiB`, `15m`, warning | `postgresql-capacity` / [runbook](../platform/postgresql/runbooks/postgresql-alerts.md#postgresqlwalretentionhigh) |
| `CloudNativePGOperatorReconcileErrors` | `sum(rate(controller_runtime_reconcile_errors_total{namespace="cnpg-system"}[5m])) > 0` | non-zero rate, `10m`, warning | `cnpg-cluster-overview` / [runbook](../platform/postgresql/runbooks/postgresql-alerts.md#cloudnativepgoperatorreconcileerrors) |

There is intentionally no backup-freshness alert because no scheduled external backup destination exists.

## Application custom alerts

Source: application repository `deploy/monitoring/prometheus-rules/application-rules.json`. All ratio and latency rules are activity-gated, so idle Stage traffic cannot fire them.

| Alert | Expression semantics | Threshold / for / severity | Dashboard / runbook | Duplicate decision |
| --- | --- | --- | --- | --- |
| `ApplicationTargetDown` | count healthy app targets | `<3`, `2m`, critical | `ip-country-api-overview` / [runbook](../../app/docs/observability.md#application-target-down) | Application-specific expected count; retain |
| `ApplicationReplicasUnavailable` | available Deployment replicas below desired | mismatch, `5m`, critical | same dashboard / [runbook](../../app/docs/observability.md#application-replicas-unavailable) | More release-specific than generic built-in; retain |
| `ApplicationHigh5xxRatio` | five-minute 5xx/request ratio after 20 requests | `>5%`, `5m`, warning | same dashboard / [runbook](../../app/docs/observability.md#application-high-5xx-ratio) | App metric semantics; retain |
| `ApplicationHighLatency` | p95 request histogram after 20 requests in ten minutes | `>1s`, `10m`, warning | same dashboard / [runbook](../../app/docs/observability.md#application-high-latency) | App metric semantics; retain |
| `ApplicationProviderErrorRatioHigh` | five-minute provider error/request ratio after 10 calls | `>5%`, `5m`, warning | same dashboard / [runbook](../../app/docs/observability.md#application-provider-errors) | Dependency-specific; retain |
| `ApplicationDatabaseErrors` | five-minute database error increase | `>2`, `5m`, warning | same dashboard / [runbook](../../app/docs/observability.md#application-database-errors) | Application-observed failures; retain |
| `ApplicationCacheHitRatioLow` | database-source/success ratio after 20 successful lookups | `<60%`, `15m`, info | same dashboard / [runbook](../../app/docs/observability.md#application-cache-hit-ratio-low) | Application behavior signal; retain |

## Upstream catalog decision

The pinned kube-prometheus-stack catalog is retained unchanged. It supplies the accepted Node readiness/CPU/memory/filesystem, Pod crash-loop, Deployment/StatefulSet replica, PVC filling, target-down, and Prometheus rule-failure coverage, including `KubeNodeNotReady`, `NodeCPUHighUsage`, `NodeMemoryHighUtilization`, `NodeFilesystemAlmostOutOfSpace`, `KubePodCrashLooping`, `KubeDeploymentReplicasMismatch`, `KubeStatefulSetReplicasMismatch`, `KubePersistentVolumeFillingUp`, `TargetDown`, and `PrometheusRuleFailures`.

The full unique upstream alert-name inventory is:

```text
AlertmanagerClusterCrashlooping, AlertmanagerClusterDown, AlertmanagerClusterFailedToSendAlerts,
AlertmanagerConfigInconsistent, AlertmanagerFailedReload, AlertmanagerFailedToSendAlerts,
AlertmanagerMembersInconsistent, CPUThrottlingHigh, ConfigReloaderSidecarErrors, KubeAPIDown,
KubeAPIErrorBudgetBurn, KubeAPITerminatedRequests, KubeAggregatedAPIDown, KubeAggregatedAPIErrors,
KubeCPUOvercommit, KubeCPUQuotaOvercommit, KubeClientCertificateExpiration, KubeClientErrors,
KubeContainerWaiting, KubeDaemonSetMisScheduled, KubeDaemonSetNotScheduled, KubeDaemonSetRolloutStuck,
KubeDeploymentGenerationMismatch, KubeDeploymentReplicasMismatch, KubeDeploymentRolloutStuck,
KubeHpaMaxedOut, KubeHpaReplicasMismatch, KubeJobFailed, KubeJobNotCompleted, KubeMemoryOvercommit,
KubeMemoryQuotaOvercommit, KubeNodeEviction, KubeNodeNotReady, KubeNodePressure,
KubeNodeReadinessFlapping, KubeNodeUnreachable, KubePdbNotEnoughHealthyPods,
KubePersistentVolumeErrors, KubePersistentVolumeFillingUp, KubePersistentVolumeInodesFillingUp,
KubePodCrashLooping, KubePodNotReady, KubeQuotaAlmostFull, KubeQuotaExceeded, KubeQuotaFullyUsed,
KubeStateMetricsListErrors, KubeStateMetricsShardingMismatch, KubeStateMetricsShardsMissing,
KubeStateMetricsWatchErrors, KubeStatefulSetGenerationMismatch, KubeStatefulSetReplicasMismatch,
KubeStatefulSetUpdateNotRolledOut, KubeVersionMismatch, KubeletClientCertificateExpiration,
KubeletClientCertificateRenewalErrors, KubeletDown, KubeletPlegDurationHigh,
KubeletPodStartUpLatencyHigh, KubeletServerCertificateExpiration,
KubeletServerCertificateRenewalErrors, KubeletTooManyPods, NodeBondingDegraded, NodeCPUHighUsage,
NodeClockNotSynchronising, NodeClockSkewDetected, NodeDiskIOSaturation, NodeFileDescriptorLimit,
NodeFilesystemAlmostOutOfFiles, NodeFilesystemAlmostOutOfSpace, NodeFilesystemFilesFillingUp,
NodeFilesystemSpaceFillingUp, NodeHighNumberConntrackEntriesUsed, NodeMemoryHighUtilization,
NodeMemoryMajorPagesFaults, NodeNetworkInterfaceFlapping, NodeNetworkReceiveErrs,
NodeNetworkTransmitErrs, NodeRAIDDegraded, NodeRAIDDiskFailure, NodeSystemSaturation,
NodeSystemdServiceCrashlooping, NodeSystemdServiceFailed, NodeTextFileCollectorScrapeError,
PrometheusBadConfig, PrometheusDuplicateTimestamps, PrometheusErrorSendingAlertsToAnyAlertmanager,
PrometheusErrorSendingAlertsToSomeAlertmanagers, PrometheusHighQueryLoad,
PrometheusKubernetesListWatchFailures, PrometheusLabelLimitHit, PrometheusMissingRuleEvaluations,
PrometheusNotConnectedToAlertmanagers, PrometheusNotIngestingSamples,
PrometheusNotificationQueueRunningFull, PrometheusOperatorListErrors,
PrometheusOperatorNodeLookupErrors, PrometheusOperatorNotReady, PrometheusOperatorReconcileErrors,
PrometheusOperatorRejectedResources, PrometheusOperatorStatusUpdateErrors, PrometheusOperatorSyncFailed,
PrometheusOperatorWatchErrors, PrometheusOutOfOrderTimestamps, PrometheusRemoteStorageFailures,
PrometheusRemoteWriteBehind, PrometheusRemoteWriteDesiredShards, PrometheusRuleFailures,
PrometheusSDRefreshFailure, PrometheusScrapeBodySizeLimitHit, PrometheusScrapeSampleLimitHit,
PrometheusTSDBCompactionsFailing, PrometheusTSDBReloadsFailing, PrometheusTargetLimitHit,
PrometheusTargetSyncFailure, TargetDown, Watchdog
```

Expressions, durations, severities, labels, and upstream annotations for this list come directly from kube-prometheus-stack `85.0.1`; the infrastructure repository does not fork them. The live rules API is the verification source for the rendered upstream details.
