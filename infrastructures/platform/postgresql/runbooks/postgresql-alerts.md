# PostgreSQL alert runbooks

Run diagnostics from Controller with `.runtime/stage/kubeconfig`. Keep port 5432 private, never print Secret values, and let CloudNativePG own instance replacement and primary selection. Start with `make postgresql-verify`; escalate immediately for write unavailability, data-integrity risk, or loss of quorum-capable replicas.

## CloudNativePGClusterNotHealthy

- Meaning and impact: at least one instance collector reports unhealthy; database health or observability is incomplete.
- Expression and timing: minimum `cnpg_collector_up` for the three Stage Pods `< 1`, `for: 5m`, severity `critical`.
- First diagnostics: `kubectl --kubeconfig .runtime/stage/kubeconfig -n database get cluster,pod,pvc`; inspect instance and operator logs plus node readiness.
- Dashboard: `cnpg-cluster-overview`, panel `PostgreSQL targets UP`.
- Mitigation and escalation: restore the affected Pod/node/PVC or collector without replacing healthy instances. Escalate when readiness or database service is affected.

## CloudNativePGNoPrimary

- Meaning and impact: no instance reports writable primary; application writes and migrations fail.
- Expression and timing: count of instances not in recovery `< 1`, `for: 1m`, severity `critical`.
- First diagnostics: inspect Cluster conditions, Lease `stage-postgresql`, Pod roles, Services, and operator events.
- Dashboard: `cnpg-cluster-overview`, panel `Primary identity`.
- Mitigation and escalation: allow the operator election to complete and restore member/network health; do not delete another Pod. Escalate immediately if the `rw` Service lacks a healthy endpoint.

## CloudNativePGInstanceDown

- Meaning and impact: a PostgreSQL scrape target is down; redundancy and read capacity are reduced.
- Expression and timing: instance `up == 0`, `for: 5m`, severity `warning`.
- First diagnostics: inspect the named Pod, node, events, PVC binding, and CloudNativePG instance logs.
- Dashboard: `cnpg-cluster-overview`, panel `PostgreSQL targets UP`.
- Mitigation and escalation: recover one instance at a time and retain its PVC. Escalate when the primary is affected or another replica degrades.

## CloudNativePGInsufficientReplicas

- Meaning and impact: the primary has fewer than two streaming replicas; HA and read redundancy are reduced.
- Expression and timing: maximum streaming replica count `< 2`, `for: 5m`, severity `warning`.
- First diagnostics: inspect both replica Pods/PVCs and query `pg_stat_replication` through the operator-managed primary.
- Dashboard: `cnpg-cluster-overview`, panel `Streaming replicas`.
- Mitigation and escalation: recover one replica and confirm streaming before touching the other. Escalate if no replica streams or the primary is unstable.

## CloudNativePGReplicationLagHigh

- Meaning and impact: a replica is more than 30 seconds behind; failover can lose recent acknowledged progress and reads may be stale.
- Expression and timing: maximum `cnpg_pg_replication_lag > 30`, `for: 10m`, severity `warning`.
- First diagnostics: inspect replay/receive state, WAL receiver, node CPU/disk, network, retained WAL, and long transactions.
- Dashboard: `cnpg-cluster-overview`, panel `Replication lag`.
- Mitigation and escalation: remove the bottleneck and let replay catch up; avoid forced failover. Escalate for increasing lag or loss of synchronous coverage.

## CloudNativePGSynchronousReplicaUnavailable

- Meaning and impact: no replica is `sync` or `quorum`; the configured synchronous durability target is not currently met.
- Expression and timing: synchronous/quorum replica sum `< 1`, `for: 2m`, severity `critical`.
- First diagnostics: inspect `pg_stat_replication.sync_state`, Cluster status, replica readiness, network, and node health.
- Dashboard: `cnpg-cluster-overview`, panel `Synchronous standby state`.
- Mitigation and escalation: restore one healthy standby; the preferred policy may keep writes available while reconciling. Escalate immediately if the condition persists or a node fails.

## PostgreSQLConnectionsHigh

- Meaning and impact: backend use exceeds 80% of `max_connections`; new application connections may be rejected.
- Expression and timing: total backends divided by maximum configured connections `> 0.8`, `for: 10m`, severity `warning`.
- First diagnostics: inspect `pg_stat_activity` by user/application/state, idle transactions, pool metrics, and slow queries.
- Dashboard: `postgresql-capacity`, panel `Connection utilization`.
- Mitigation and escalation: end confirmed abandoned sessions and fix client pooling/leaks; do not raise the limit without memory review. Escalate at saturation or user-visible connection errors.

## PostgreSQLDeadlocksDetected

- Meaning and impact: deadlocks occur continuously, causing transaction rollback and request failures.
- Expression and timing: summed five-minute deadlock rate `> 0`, `for: 5m`, severity `warning`.
- First diagnostics: inspect PostgreSQL deadlock logs, blocking lock graphs, query fingerprints, and affected application routes.
- Dashboard: `postgresql-capacity`, panel `Deadlocks`.
- Mitigation and escalation: correct transaction ordering and use bounded safe retries. Escalate for repeated user-facing failures or unknown lock owners.

## PostgreSQLStorageAlmostFull

- Meaning and impact: a PostgreSQL PVC exceeds 85%; a full volume can stop writes or an instance.
- Expression and timing: maximum PVC used/capacity ratio `> 0.85`, `for: 15m`, severity `critical`.
- First diagnostics: inspect PVC utilization, database/table growth, WAL retention, temporary files, and node filesystem headroom.
- Dashboard: `postgresql-capacity`, panel `Storage utilization`.
- Mitigation and escalation: remove only understood data through SQL lifecycle controls or increase Ansible-owned storage; never delete data-directory files. Escalate immediately above 90% or with rapid growth.

## PostgreSQLWALRetentionHigh

- Meaning and impact: a slot retains more than 1 GiB of WAL; disk exhaustion risk grows.
- Expression and timing: maximum retained WAL `> 1073741824` bytes, `for: 15m`, severity `warning`.
- First diagnostics: inspect replication slots, replica replay progress, receiver state, and the consumer owner.
- Dashboard: `postgresql-capacity`, panel `WAL retention`.
- Mitigation and escalation: recover the consumer; remove a slot only after confirming ownership and recovery consequences. Escalate when retention continues growing or storage crosses 85%.

## CloudNativePGOperatorReconcileErrors

- Meaning and impact: the operator has sustained reconciliation errors; declared database state may stop converging.
- Expression and timing: five-minute reconcile-error rate `> 0`, `for: 10m`, severity `warning`.
- First diagnostics: inspect the CloudNativePG operator Deployment/logs, events, webhook readiness, CRD compatibility, and affected resource conditions.
- Dashboard: `cnpg-cluster-overview`, panel `Operator reconcile rate`.
- Mitigation and escalation: correct the rejected resource or platform dependency while keeping pinned operator/CRD versions aligned. Escalate when cluster health or failover control is affected.

## Backup limitation

No scheduled external backup destination exists, so no successful-backup freshness alert is defined. Local-path PVCs and embedded replicas are not off-cluster backup. Treat an external backup system as an operational prerequisite before this data is considered recoverable from multi-node or site loss.
