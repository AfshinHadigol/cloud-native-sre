# Cloud Native SRE

**Historical Engineering Portfolio · July 2026 development · December 2026 presentation and validation**

This case study shows how cloud provisioning, Kubernetes platform operations, and application delivery fit together. An IP-to-country API with a PostgreSQL cache provides the workload for demonstrating infrastructure automation, namespace-scoped delivery, health checks, and observability.

The snapshot preserves the documented portfolio work and its dated validation evidence. It is intended for engineering review and isolated local demonstration. See the [dated image assessment](docs/image-audit.md) for known dependency risks and the boundaries of that review.

## Architecture

```mermaid
flowchart LR
    Terraform --> VM[ArvanCloud VMs and security group]
    Terraform --> Inventory[Generated Ansible inventory]
    Inventory --> Ansible
    Ansible --> K3s[Three K3s servers with embedded etcd]
    K3s --> Monitoring[Prometheus, Grafana and Alertmanager]
    K3s --> Database[CloudNativePG]
    GitLab[External GitLab CI and registry] --> Chart[Generic application Helm chart]
    Chart --> App[FastAPI workload and migration Job]
    App --> Database
    App --> Monitoring
```

| Owner | Responsibilities |
| --- | --- |
| Terraform | ArvanCloud VM and network lifecycle, cloud outputs, and generated inventory |
| Ansible and platform operators | K3s bootstrap and quorum, monitoring and database reconciliation, app namespace and deployment permissions |
| GitLab CI/CD | App validation and image build, then immutable image publication and Helm delivery from protected release tags |
| Application | IP validation, cache-aside lookups, schema migrations, readiness and liveness, telemetry and alert definitions |

GitLab runners, registry access, cloud credentials, and a deployment target are operator-provided prerequisites. The combined repository stores the application under `app/`. Its GitLab delivery configuration expects that directory's contents at the root of an application project. See the [CI/CD contract](app/docs/ci-cd.md) and [platform delivery handoff](infrastructures/docs/05-application-delivery-platform.md).

## Run the application locally

With Docker Engine and Docker Compose, run from the repository root:

```sh
docker compose up --build --wait
curl --fail http://127.0.0.1:8080/health/ready
curl --fail http://127.0.0.1:8080/api/v1/lookups \
  --header 'Content-Type: application/json' --data '{"ip":"8.8.8.8"}'
docker compose down
```

Open `http://127.0.0.1:8080` for the browser UI or `/metrics` for Prometheus exposition. The demo uses a deterministic fake provider and a private PostgreSQL container with disposable data. It binds the API to loopback and needs no IPinfo, cloud, or GitLab credentials. Set `DEMO_PORT` when the default host port is occupied. See the [app guide](app/README.md) for a Python and PostgreSQL development setup and the test suite.

## Reliability and operating boundaries

- Three K3s servers form an embedded-etcd quorum. Terraform and Ansible have separate ownership and validation steps. The [infrastructure guide](infrastructures/README.md) documents setup, generated files and lifecycle targets.
- CloudNativePG defines a primary, two replicas and a synchronous standby requirement. Node-local PVCs and the absence of scheduled off-cluster backups limit disaster recovery. Controlled recovery and logical restore procedures require an isolated target. See the [PostgreSQL guide](infrastructures/docs/04-postgresql.md).
- Application readiness and liveness serve different purposes. Metrics, dashboards, and availability burn-rate alerts connect user-visible failures to operational runbooks. See [application observability](app/docs/observability.md) and the [platform alert inventory](infrastructures/docs/alert-inventory.md).
- The deployment identity is namespace-scoped. The migration Job and application runtime use separate PostgreSQL identities. Review the [application deployment contract](app/docs/deployment-contract.md).

## Verification

The local qualification recorded **138 passing tests** across the unit/API and PostgreSQL suites. Terraform validation, Ansible syntax, Helm render checks and the local container smoke test also passed. The [validation report](docs/validation.md) lists the versions, test scope and limitations. The [GitHub workflow](.github/workflows/validate.yml) runs isolated checks on GitHub, while GitLab defines the protected-tag release process.

## Provenance and license

Afshin Hadigol maintains this portfolio, which grew from a research and engineering assessment. ArvanCloud and IPinfo are named for their respective integrations. See the [provenance and attribution notes](docs/provenance.md) for the licensing status and upstream components.
