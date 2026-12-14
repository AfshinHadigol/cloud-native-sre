# Cloud Native SRE infrastructure

This infrastructure component defines the single `stage` environment for IP Country API. It owns the ArvanCloud machines and network policy, the generated Ansible inventory, a three-server K3s cluster, monitoring, PostgreSQL, and the namespace-scoped application delivery handoff. GitLab and its Runners are external services.

## Architecture and ownership

```mermaid
flowchart LR
  Make[Make command interface] --> Terraform[Terraform]
  Make --> Ansible[Ansible]
  Terraform --> Cloud[ArvanCloud VMs and security group]
  Terraform --> Inventory[Generated Stage inventory]
  Inventory --> Ansible
  Ansible --> K3s[Three-server K3s and embedded etcd]
  Ansible --> Operators[Kubernetes Operators]
  Operators --> Monitoring[kube-prometheus-stack]
  Operators --> PostgreSQL[CloudNativePG]
  GitLab[GitLab CI/CD] --> Chart[Generic application Helm Chart]
  Chart --> App[IP Country API]
  App --> Monitoring
  App --> PostgreSQL
```

- Make invokes lifecycle commands in a reviewable order; it does not own Terraform State or Kubernetes resources.
- Terraform owns the three ArvanCloud machines, shared Security Group and rules, outputs, private local State, and generated `.runtime/stage/hosts.ini`.
- Ansible prepares inventory nodes, installs K3s, and reconciles platform resources. It does not create VMs.
- K3s runs three server/control-plane/embedded-etcd members. The first generated node is the bootstrap server; all three are voters.
- The K3s Helm Controller, Prometheus Operator, and CloudNativePG Operator continuously reconcile their in-cluster desired state.
- GitLab CI/CD validates, builds, publishes, and deploys the application from a protected timestamped release tag using an immutable image digest.
- Controller is the administrative execution host. It holds the repositories and ignored runtime material; it is not a K3s inventory target.

## Repository map

| Path | Purpose |
| --- | --- |
| `terraform/` | ArvanCloud resources, prefix/count model, outputs, and inventory template |
| `ansible/` | Inventory, playbooks, roles, and platform variables |
| `platform/monitoring/` | Monitoring values, 16 dashboard sources, platform alerts, and runbooks |
| `platform/postgresql/` | CloudNativePG cluster, database catalog, dashboards, alerts, and runbooks |
| `platform/helm/` | Reusable `generic-application` Chart |
| `.runtime/stage/` | Ignored mode-restricted files and generated verification output |
| `docs/` | Component procedures and the complete Stage runbook |

## Credentials

`.runtime/stage/secrets.env` is the authorized credential source for this local Stage environment. `scripts/materialize-stage-secrets.sh` validates it and writes only below ignored `.runtime/stage/`: directories use mode `0700` and sensitive files use mode `0600`.

- `ARVAN_API_TOKEN` is the operator-provided value; materialization exports it as `TF_VAR_arvan_api_token` for Terraform.
- `SSH_PRIVATE_KEY_B64` becomes the existing Ansible operational identity at `.runtime/stage/id_rsa` after Base64 decoding and SSH-key validation.
- `KUBECONFIG_B64` becomes the administrative `.runtime/stage/kubeconfig`.
- `APP_DEPLOYER_KUBECONFIG_B64` becomes the restricted application deployer kubeconfig.
- Registry reader credentials are decoded only into `.runtime/stage/app-delivery/` and are never written into documentation or verification output.

Initialize ignored local inputs from the published examples:
```sh
umask 077
install -d -m 0700 .runtime/stage
install -m 0600 scripts/stage-secrets.env.example .runtime/stage/secrets.env
install -m 0600 terraform/environments/stage.tfvars.example .runtime/stage/stage.tfvars
```
Fill both files with operator-owned values. Set `SRE_CONTROLLER_MANAGEMENT_IP` when the controller has a management address that is separate from the interfaces Ansible discovers locally. Set `SRE_MONITORING_RUNBOOK_URL` and `SRE_POSTGRESQL_RUNBOOK_URL` to the published runbook URLs if alert annotation links need to resolve from an external alerting UI. Keep review copies of state and plans in restricted storage. For team or production use, select an access-controlled remote backend and secret manager.

Terraform uses the ArvanCloud key pair selected by `instance_key_pair_name` as the dedicated bootstrap identity for every new K3s instance. The cloud key pair holds only the Controller public key, which cloud-init installs for the image user at creation; Terraform never stores or transfers the matching private identity. If the Ansible key differs from the bootstrap key, authorize its public key on each node during initial access setup. The two identity contracts and fingerprint checks are documented in [Terraform procedure](docs/01-terraform.md#ssh-network-and-key-evidence).

## Platform services

kube-prometheus-stack provides Prometheus, Alertmanager, Grafana, kube-state-metrics, and node exporters. Prometheus and Alertmanager are private `ClusterIP` services. Grafana is authenticated and has NodePort `30300`. The example network policy leaves NodePort ingress disabled. ServiceMonitor and PodMonitor resources provide declarative target discovery; PrometheusRule resources provide declarative alerts; labeled ConfigMaps are consumed by the Grafana sidecar. Operators do not add targets or dashboards through a UI.

CloudNativePG manages `stage-postgresql` with one primary and two replicas on separate nodes. Synchronous replication requires `ANY 1` healthy standby. The `rw` Service follows the primary, `ro` selects replicas, and `r` selects all readable instances. Each instance uses a 10-GiB `local-path` PVC. This storage is node-local and no scheduled external backup destination exists.

The delivery handoff owns Namespace `ip-country-api`, bounded RBAC, a restricted kubeconfig, Registry pull access, and separate runtime and migration database Secrets. The application release owns its Deployment, migration Job, Service, ServiceMonitor, PrometheusRule, and dashboard ConfigMap.

## Command matrix

Run commands from `infrastructures/` on the controller.

| Command | Owner | Purpose | Prerequisite | Expected output | Mutation scope | Safe rerun | Stop condition |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `make secrets` | Materializer script | Validate and materialize Stage credentials | Authorized credential file | Mode-restricted runtime files | Ignored `.runtime/stage/` only | Yes; byte-stable | Invalid field, Base64, key, or mode |
| `make terraform-init` | Terraform | Initialize the private local backend and pinned providers | Materialized token and Terraform 1.15.8 | Initialized backend and `.terraform/` cache | Provider cache only | Yes | Backend, version, or checksum failure |
| `make terraform-validate` | Terraform | Check formatting, schema, and variable contracts | Initialized providers | Successful fmt and validation results | None | Yes | Any formatting or validation error |
| `make terraform-plan` | Terraform | Live-refresh and save the Stage plan | Valid configuration, State, and token | Binary plan and readable rendering | Plan files only; no cloud or State mutation | Yes; review every fresh plan | Provider failure or unexplained action |
| `make terraform-apply` | Terraform | Apply the exact saved plan | Reviewed, current `stage.tfplan` | Applied resources, State, and generated inventory | Declared ArvanCloud resources and local State | No; never reuse an applied or stale plan | Plan mismatch, stale plan, or apply failure |
| `make terraform-output` | Terraform | Export current outputs as JSON | Applied State | `.runtime/stage/verification/terraform-outputs.json` | Ignored verification output only | Yes | Missing State or invalid output JSON |
| `make terraform-all` | Make and Terraform | Init, validate, plan, request exact `yes`, apply, export outputs, and prove no drift | Explicit approval after reviewing the regenerated plan | Applied Stage, output JSON, and exit-0 no-drift plan | May create or change declared ArvanCloud resources and State | Only after reviewing a fresh plan | Review mismatch, prompt mismatch, apply error, or drift |
| `make ansible-inventory` | Ansible | Parse the Terraform-generated inventory | Materialized SSH key and `.runtime/stage/hosts.ini` | Three-server group graph | None | Yes | Missing, duplicate, or invalid target/group |
| `make ansible-preflight` | Ansible | Run read-only node and platform checks | Reachable inventory nodes | Zero-change preflight recap | None | Yes | Identity, reachability, sudo, capacity, or partial-state failure |
| `make ansible-prepare` | Ansible | Converge Ubuntu prerequisites | Successful preflight | Prepared inventory nodes | Inventory hosts only | Yes; converges to zero changes | Any package, kernel, swap, or filesystem assertion fails |
| `make k3s-install` | Ansible | Install pinned K3s and form embedded-etcd quorum | Prepared nodes | Three Ready K3s servers and administrative kubeconfig | Inventory hosts and K3s datastore | Yes; declarative | Checksum, join, API, or quorum failure |
| `make k3s-verify` | Ansible | Verify nodes, etcd, components, storage, and security | Healthy K3s | Read-only health recap | None | Yes | Any node, member, component, or policy assertion fails |
| `make k3s` | Make and Ansible | Run inventory, preflight, preparation, K3s installation, and verification | Terraform-created inventory nodes | Three-server K3s/etcd platform | K3s hosts only; never creates VMs | Yes; declarative | Any subordinate target fails |
| `make monitoring` | Make and Ansible | Reconcile and verify Prometheus, Grafana, and Alertmanager | Healthy K3s | Ready monitoring stack, dashboards, rules, and UP targets | `monitoring` resources and dashboard ConfigMaps | Yes; declarative | Preflight, reconciliation, target, dashboard, or alert failure |
| `make postgresql` | Make and Ansible | Reconcile CloudNativePG and the three-instance PostgreSQL cluster | Healthy monitoring | One primary, two replicas, Services, PVCs, and UP targets | `cnpg-system` and `database` resources | Yes; declarative | Operator, primary, replica, storage, or metrics failure |
| `make postgresql-databases` | Ansible | Reconcile reviewed databases, roles, grants, and credential Secrets | Catalog and healthy cluster | Catalog identities, grants, and stable Secrets | Catalog-named database resources | Yes; second run must be zero-change | Catalog, privilege, login, or Secret validation failure |
| `make app-delivery-provision` | Ansible | Reconcile application Namespace, bounded RBAC, pull Secret, and kubeconfig | Healthy K3s and Registry access | Restricted application delivery handoff | `ip-country-api` delivery resources | Yes; declarative | Excessive RBAC, TLS, Registry, or kubeconfig failure |
| `make app-database-secrets-publish` | Ansible | Publish distinct runtime and migration Secrets | Provisioned app Namespace and database catalog | Two validated application database Secrets | Exactly two app-Namespace Secrets | Yes; byte-stable | Missing source, identity overlap, key mismatch, or exposure |
| `make app-delivery-verify` | kubectl | Verify allowed/denied RBAC and handoff metadata | Provisioned delivery contract | Passing authorization checks and metadata listing | None | Yes | Permission boundary or required resource mismatch |

Additional focused targets are documented in [Ansible](ansible/README.md), [monitoring](docs/03-monitoring.md), [PostgreSQL](docs/04-postgresql.md), and [application delivery](docs/05-application-delivery-platform.md). Destructive recovery tests and database credential publication are never implicit in `site.yml`.

## Target health contract

Acceptance requires three Ready K3s nodes, three healthy etcd voters with one leader, all Prometheus targets UP, 19 unique Grafana dashboards, one PostgreSQL primary and two synchronous-capable replicas, three Ready application replicas, Watchdog as the only firing alert, two consecutive `site.yml` runs with zero changes/failures/unreachable hosts, and a live-refresh Terraform plan with no changes.

## Documentation

- [Terraform procedure](docs/01-terraform.md)
- [Ansible and K3s lifecycle](docs/02-ansible-k3s.md)
- [Monitoring operations](docs/03-monitoring.md)
- [PostgreSQL operations](docs/04-postgresql.md)
- [Application delivery platform](docs/05-application-delivery-platform.md)
- [Dashboard audit](docs/monitoring-dashboard-audit.md)
- [Alert inventory](docs/alert-inventory.md)
- [Complete from-zero Stage runbook](docs/from-zero-runbook.md)
- [Platform alert runbooks](platform/monitoring/runbooks/platform-alerts.md)
- [PostgreSQL alert runbooks](platform/postgresql/runbooks/postgresql-alerts.md)

## Operational safety

Always review a fresh Terraform saved plan before applying it. `make terraform-all` is the only documented cloud-mutation path and requires interactive confirmation. Normal Ansible lifecycle runs do not modify cloud resources. Do not print credential files, expose PostgreSQL, Prometheus, or Alertmanager publicly, patch generated dashboard ConfigMaps manually, or edit dashboards through Grafana. Generated verification output belongs only in ignored `.runtime/stage/verification/`.
