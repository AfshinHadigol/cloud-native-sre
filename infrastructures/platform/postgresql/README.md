# Stage PostgreSQL platform

CloudNativePG 1.30.0 owns `stage-postgresql` in Namespace `database`. Chart `0.29.0`, its SHA-256, the operator image digest, and the PostgreSQL 18.4 image digest are pinned in Ansible variables. The K3s Helm Controller owns the operator release in `cnpg-system`.

The cluster has three instances with required `kubernetes.io/hostname` anti-affinity: one primary and two replicas on three separate K3s nodes. `stage-postgresql-rw` routes writes to the current primary, `stage-postgresql-ro` routes to replicas, and `stage-postgresql-r` routes to every readable instance. All three Services are ClusterIP-only on port 5432.

Each instance owns one 10-GiB `local-path` PVC. PostgreSQL HA protects service continuity through replicas. Local node storage is not off-cluster backup, and simultaneous loss of multiple nodes can cause data loss. VolumeSnapshot and CSI snapshot capability are not installed. Logical `pg_dump` backup and temporary restore are verified; external scheduled backup transport is not configured.

PostgreSQL waits for one synchronous standby when a healthy standby is available and uses preferred data durability so writes remain available during a short standby interruption. Direct superuser access is disabled. Memory, WAL, checkpoint, timeout, slow-query logging, I/O timing, and `pg_stat_statements` settings are sized for the current four-vCPU, eight-GiB nodes.

The non-secret database catalog is [stage.yml](databases/stage.yml). `ip_country` uses three identities:

- `ip_country_owner` owns the database and `public` schema and is not an application runtime identity.
- `ip_country_migration` is a member of the owner role and is reserved for schema changes.
- `ip_country_app` has CONNECT, schema USAGE, table SELECT/INSERT/UPDATE/DELETE, and sequence usage without administrative privileges.

CloudNativePG `DatabaseRole` resources own role attributes and Secret references. The `Database` resource declares the database, schema, owner, and `pg_stat_statements` extension. Explicit catalog reconciliation also verifies each declared extension on the live primary and creates it only when absent because CR status alone is not sufficient live-state proof after a primary change. An idempotent controlled SQL step owns grants and default privileges because the Database CRD has no grant model.

Source credentials live only in Namespace `database` as `ip-country-db-owner`, `ip-country-db-migration`, and `ip-country-db-runtime`. Stable password recovery fields live in the private `.runtime/stage/secrets.env`. Materialized administrative files live under ignored `.runtime/stage/` with mode `0600`.

Database reconciliation is explicit:

```bash
make postgresql-databases
```

Credential publication is also explicit and requires the application-owned target Namespace to exist:

```bash
ANSIBLE_CONFIG=ansible/ansible.cfg ansible-playbook \
  -i .runtime/stage/hosts.ini \
  ansible/playbooks/31-publish-postgresql-app-credentials.yml
```

The application contract mounts existing Secrets: runtime Pods use `ip-country-database`, and the migration Job uses `ip-country-database-migration`. GitLab does not carry the production `DATABASE_URL`.

Prometheus discovers the operator through its native PodMonitor and discovers exactly one endpoint per PostgreSQL Pod through the cluster PodMonitor. Grafana folder `07 — PostgreSQL` contains the cluster overview and performance/capacity dashboards. The alert rules use existing severity receivers and correlated inhibition. Runbooks are in [postgresql-alerts.md](runbooks/postgresql-alerts.md).

Controlled primary failover, single-replica Pod recovery, and logical backup/restore are explicit commands. Normal `site.yml` reconciliation does not trigger these operations.
