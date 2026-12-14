# Validation evidence

The local results below were recorded on 2026-12-14 for the application and infrastructure snapshot reproduced in this portfolio. The table identifies the environment and limits of each check.

| Check | Result | Coverage |
| --- | --- | --- |
| Python 3.12.13 and uv 0.11.20 | Pass | Frozen dependency install, lock check, Ruff format and lint, mypy on 34 source files and **131 passing unit/API tests**, including browser-interface response tests. |
| PostgreSQL 16 integration | Pass | Alembic upgrade and schema check against a disposable PostgreSQL instance. **7 passing integration tests**, for **138 total passing tests** across both suites. |
| Terraform 1.15.8 | Pass | Recursive formatting, provider initialization with the backend disabled and lock file read-only, and configuration validation. Cloud plan and apply were outside this run. |
| Ansible core 2.21.2 | Pass | Inventory graph from three example hosts, syntax on all 18 playbooks and a credential materializer check using synthetic input. No remote hosts were contacted. |
| Helm 4.1.3 and PostgreSQL manifests | Pass | Helm lint, template, seven render cases and the PostgreSQL static validator. Templates were evaluated locally. |
| GitLab delivery contract | Pass, static | CI configuration, release gates, Dockerfile, monitoring and repository validators. A hosted GitLab pipeline and release were outside this run. |
| Docker Compose local smoke test | Pass with mirror override | Container build and startup, liveness, DB/schema readiness, web UI, lookup, second-request database cache hit and Prometheus metrics. Docker Hub returned HTTP 403. The local build used the same pinned Python digest from a public mirror with the bundled builder frontend and a mirrored PostgreSQL 16 image. |
| Runtime Python dependencies | Pass | `pip-audit` reported no known advisories in the frozen runtime export after the dependency update. This result is scoped to the audit date and Python dependencies. |

The [GitHub validation workflow](../.github/workflows/validate.yml) runs Python and PostgreSQL tests, static delivery checks, Ansible syntax and Helm rendering using disposable runner resources. It needs no deployment credentials. The [GitLab pipeline](../app/.gitlab-ci.yml) defines the application build and protected-tag delivery flow.

Both GitHub jobs passed on the first private review run on 2026-12-14. The workflow exercised PostgreSQL 18.4 in CI, independently of the PostgreSQL 16 local results above. See the [container image assessment](image-audit.md) for the open image-security findings.

Live ArvanCloud provisioning, Kubernetes reconciliation, deployment, SLO performance and disaster recovery are outside this evidence. Production and security acceptance require their own review.
