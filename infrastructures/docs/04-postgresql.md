# PostgreSQL operations

All commands run from the infrastructure repository root on Controller. Inputs are the Terraform-generated inventory, protected kubeconfig, pinned source, and reviewed database catalog. Commands never print Secret values unless an administrator explicitly runs a credential inspection command.

## Platform preflight

- Command: `make postgresql-preflight`
- Input: Stage inventory, K3s API, monitoring APIs, node metrics, disk state, and installed resource state.
- Output: sanitized node, etcd, monitoring, storage, snapshot-capability, and capacity summary.
- Mutation: none; the play reports `changed=0`.
- Failure condition: unhealthy node or etcd member, unsupported K3s version, missing discovery, DOWN target, insufficient capacity, partial CloudNativePG resources, orphan PVC, duplicate Secret, or public PostgreSQL Service.
- Verification: `changed=0`, `failed=0`, and `unreachable=0`.

## Operator installation

- Command: `make cloudnativepg-install`
- Input: Chart `0.29.0`, AppVersion `1.30.0`, package SHA-256 `668e065ff53508d58238788fd35b355a925060843629a951df0e6a9362e6d32f`, and pinned operator digest.
- Output: K3s `HelmChartConfig` and `HelmChart`, established CRDs, Ready operator/webhook, and one UP operator metrics target.
- Mutation: the K3s Helm Controller reconciles Namespace `cnpg-system` and the operator release.
- Failure condition: checksum or metadata mismatch, missing Cluster/Database/DatabaseRole/ScheduledBackup/Pooler capability, failed Helm reconciliation, unready webhook, or missing target.
- Verification: `kubectl --kubeconfig .runtime/stage/kubeconfig -n cnpg-system get deployment,pod,podmonitor`.

## Cluster creation, storage, and placement

- Command: `make postgresql-cluster`
- Input: pinned PostgreSQL `18.4-system-trixie` digest, three instances, required hostname anti-affinity, and three 10-GiB `local-path` claims.
- Output: healthy `stage-postgresql`, three Ready Pods on distinct nodes, and three Bound PVCs.
- Mutation: Namespace `database`, monitoring-query ConfigMap, Cluster, PodMonitor, internal Services, Pods, and PVCs are reconciled.
- Failure condition: server-side schema rejection, incomplete readiness, shared node placement, unbound PVC, or a non-ClusterIP Service.
- Verification: `make postgresql-verify`.

## Internal Services

- Command: `kubectl --kubeconfig .runtime/stage/kubeconfig -n database get service stage-postgresql-rw stage-postgresql-ro stage-postgresql-r`.
- Input: CloudNativePG-managed Service state.
- Output: three ClusterIP Services on 5432.
- Mutation: none.
- Failure condition: NodePort, LoadBalancer, ExternalName, missing Service, or public Security Group exposure.
- Verification: the write DNS is `stage-postgresql-rw.database.svc.cluster.local:5432`.

## Synchronous replication

- Command: `make postgresql-verify`.
- Input: Cluster status and live `pg_stat_replication` from the current primary.
- Output: one primary, two streaming replicas, at least one synchronous `quorum` candidate, and a non-empty `synchronous_standby_names`.
- Mutation: none.
- Failure condition: missing primary, fewer than two streaming replicas, no synchronous standby, or permanent lag.
- Verification: the play reports the primary and synchronous replica count without credentials.

## Monitoring discovery

- Command: `make postgresql-verify`.
- Input: native PodMonitor resources, Prometheus target API, dashboards, rules, Grafana API, and Alertmanager status.
- Output: one UP operator target, exactly three UP PostgreSQL targets, zero DOWN PostgreSQL targets, two live dashboards, eleven rules, valid routing/inhibition, and Watchdog as the only accepted firing alert.
- Mutation: none.
- Failure condition: missing or DOWN target, empty dashboard expression, PromQL error, missing dashboard/folder/rule, unexpected alert, or invalid routing.
- Verification: review the command recap and ignored output under `.runtime/stage/verification/`.

## Database catalog and adding a database

- Command: edit `platform/postgresql/databases/stage.yml`, run `python3 ansible/roles/postgresql_verify/files/static-validate.py --root .`, then run `make postgresql-databases`.
- Input: one reviewed catalog entry following `platform/postgresql/databases/example.yml`.
- Output: stable Secrets, three native DatabaseRole resources, one native Database resource, declarative extension/schema, a live-primary extension check, grants, and login/restriction checks. Grant reconciliation checks every current table and sequence and installs default privileges for both the owner and migration roles, so a newly migrated table is immediately usable by the restricted runtime role without granting schema creation or elevated role attributes.
- Mutation: only resources named by the new catalog entry are reconciled; existing passwords remain stable.
- Failure condition: duplicate or unsafe identifier, invalid Secret name, unavailable cluster, native reconciliation error, missing declared extension, login failure, or excessive runtime privilege.
- Verification: run `make postgresql-databases` again and require `changed=0`.

## Credential locations and inspection

The Kubernetes source is Namespace `database` and the Secret named by the catalog. The recoverable source is `.runtime/stage/secrets.env`. Protected materialization is under `.runtime/stage/` with mode `0600`.

Metadata inspection does not expose values:

```bash
kubectl --kubeconfig .runtime/stage/kubeconfig -n database get secret
```

The following commands explicitly expose a credential to the current terminal and must not be captured in logs or evidence:

```bash
kubectl --kubeconfig .runtime/stage/kubeconfig -n database \
  get secret ip-country-db-runtime -o jsonpath='{.data.username}' | base64 --decode
kubectl --kubeconfig .runtime/stage/kubeconfig -n database \
  get secret ip-country-db-runtime -o jsonpath='{.data.password}' | base64 --decode
kubectl --kubeconfig .runtime/stage/kubeconfig -n database \
  get secret ip-country-db-runtime -o jsonpath='{.data.uri}' | base64 --decode
```

## Application Secret publication

- Command: `ANSIBLE_CONFIG=ansible/ansible.cfg ansible-playbook -i .runtime/stage/hosts.ini ansible/playbooks/31-publish-postgresql-app-credentials.yml`.
- Input: approved runtime/migration source Secrets and an existing application-owned Namespace.
- Output: separate runtime and migration target Secrets without value output.
- Mutation: target Secrets are created or updated idempotently; no Namespace is created.
- Failure condition: absent target Namespace or source Secret.
- Verification: inspect target Secret metadata and keys only. The application contract uses `runtimeSecret.create: false`, `runtimeSecret.existingSecret: ip-country-database`, and `migration.secret.existingSecret: ip-country-database-migration`.

## Controlled failover and replica recovery

- Command: `make postgresql-recovery-test`.
- Input: healthy cluster, reconciled `ip_country`, and UP PostgreSQL targets.
- Output: original/new primary, recovery duration, timeline check, durable row check, rw Service endpoint check, synchronous recovery, replica Pod replacement, stable PVC UID, and restored targets.
- Mutation: one primary Pod and then one replica Pod are deleted sequentially; PVCs and the Cluster remain.
- Failure condition: no different primary, data loss, incorrect rw endpoint, unhealthy replication, changed PVC UID, or target recovery failure.
- Verification: `.runtime/stage/postgresql/recovery-result.txt` and the command recap.

## Logical backup and restore verification

- Command: `make postgresql-backup-restore-test`.
- Input: healthy `ip_country` containing the deterministic recovery probe.
- Output: custom-format `pg_dump` SHA-256, temporary database restore, schema/row validation, temporary database removal, and dump cleanup.
- Mutation: a mode-0600 dump exists only under `.runtime/stage/postgresql-backups/` during the test and a temporary verification database is created and dropped.
- Failure condition: dump failure, empty dump, restore failure, row mismatch, or cleanup failure.
- Verification: `.runtime/stage/postgresql/backup-restore-result.txt`. External scheduled backup transport is not configured; production operation requires an external object-store destination.

## Idempotent reconciliation

- Command: run `make postgresql-databases` twice, then `ANSIBLE_CONFIG=ansible/ansible.cfg ansible-playbook -i .runtime/stage/hosts.ini ansible/playbooks/site.yml` twice.
- Input: fully reconciled K3s, monitoring, PostgreSQL, and database catalog state.
- Output: each final run reports `changed=0`, `failed=0`, and `unreachable=0`.
- Mutation: none.
- Failure condition: password rotation, Pod restart, PVC replacement, repeated grant changes, dashboard rewrite, or any non-zero recap field.
- Verification: both command recaps contain `changed=0`, `failed=0`, and `unreachable=0`.
