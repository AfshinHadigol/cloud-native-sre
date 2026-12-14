# IP Country API

## Project overview

IP Country API is a Python 3.12 FastAPI service that resolves IPv4 and IPv6 addresses to country information. PostgreSQL provides a persistent cache-aside store, and IPinfo supplies country data when a valid address is not cached. The service exposes health endpoints, Prometheus metrics, a JSON API, and a browser interface.

GitLab CI/CD validates the application, builds an immutable container image, publishes protected releases to the GitLab Container Registry, and deploys to K3s through an infrastructure-owned generic Helm Chart. See the [architecture](docs/architecture.md), [CI/CD flow](docs/ci-cd.md), and [deployment contract](docs/deployment-contract.md) for the operational model.

## Request flow

1. A client submits an address to `POST /api/v1/lookups`.
2. The API validates and normalizes the IPv4 or IPv6 value.
3. The service checks PostgreSQL for a non-expired cache record.
4. A cache hit is returned immediately.
5. A cache miss calls IPinfo, persists the result with an expiry, and returns it to the client.

Concurrent writes converge on the normalized IP-address primary key. Provider and database failures are returned through stable application error responses.

## Repository structure

- `src/ip_country_api/`: API routes, domain logic, providers, persistence, metrics, web assets, and process entry point.
- `tests/`: unit, API, browser-interface, and PostgreSQL integration tests.
- `migrations/` and `alembic.ini`: Alembic schema definitions and execution configuration.
- `deploy/`: generic Helm values contract, runtime rendering and verification scripts, and application monitoring sources.
- `docs/`: architecture, build, CI/CD, variable, deployment, and observability documentation.
- `Dockerfile`: pinned multi-stage application image.
- `pyproject.toml` and `uv.lock`: direct dependency declarations and locked resolution.
- `.gitlab-ci.yml`: the two-stage GitLab Pipeline.

## Local development

Requirements:

- Python `3.12`
- uv `0.11.20`
- a development PostgreSQL database

Install the locked dependency graph:

```sh
uv sync --frozen --all-groups
```

Configure a local test runtime and start the API:

```sh
export APP_ENV=test
export GEOIP_PROVIDER=fake
export TRUSTED_HOSTS=localhost
export DATABASE_URL=postgresql+psycopg://app:local-only@localhost:5432/ip_country
uv run alembic upgrade head
uv run python -m ip_country_api.run
```

Run the local validation suite:

```sh
uv lock --check
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest -m "unit or api"
export TEST_DATABASE_URL="$DATABASE_URL"
uv run pytest -m integration
```

The integration suite must use a disposable or dedicated test database because it exercises Alembic and truncates application test data.

## Container build

The `Dockerfile` uses a Python 3.12 slim image pinned by manifest digest. The runtime image:

- runs as UID/GID `10001:10001`;
- exposes TCP port `8080`;
- supports a read-only root filesystem with a writable `/tmp` tmpfs;
- carries OCI title, description, source, revision, and version metadata;
- contains no runtime database or provider credentials.

Build and smoke-test locally:

```sh
docker build -t ip-country-api:local .
docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --add-host=host.docker.internal:host-gateway \
  -p 8080:8080 \
  -e APP_ENV=test \
  -e GEOIP_PROVIDER=fake \
  -e DATABASE_URL=postgresql+psycopg://app:local-only@host.docker.internal:5432/ip_country \
  ip-country-api:local
```

In another terminal:

```sh
curl --fail -H 'Host: localhost' http://localhost:8080/health/live
curl --fail -H 'Host: localhost' http://localhost:8080/health/ready
test "$(curl --silent --output /dev/null --write-out '%{http_code}' \
  -H 'Host: untrusted.example.test' http://localhost:8080/health/live)" = 400
```

`TRUSTED_HOSTS` normally uses a comma-separated allow-list without schemes, ports, or empty
entries. Stage explicitly uses the sole value `*` so Kubernetes probes, Pod-target Prometheus
scrapes, NodePort clients, and other Stage verification requests can retain their natural Host
headers. Mixed policies such as `localhost,*` are rejected. Production must replace this
Stage-only wildcard with explicit Service and public DNS names. Kubernetes
probes connect to the Pod IP but send `Host: localhost`, keeping transport routing separate
from HTTP Host validation.

Detailed inputs and image behavior are documented in [Build](docs/build.md).

## GitLab Pipeline

The Pipeline contains exactly two stages: `build` and `deploy`.

### Main

```text
main
└── build_validate
    └── build_image (local validation image only)
```

`build_validate` performs frozen dependency installation, static analysis, unit/API tests, disposable PostgreSQL integration tests, Alembic checks, and source-contract validation. `build_image` builds and inspects the container, smoke-tests liveness, and deletes the local image. Main does not push to the Registry and does not deploy.

### Protected release tag

```text
protected prod-* tag on remote main
└── build_validate
    └── build_image (publish release and commit tags)
        └── deploy (immutable digest, generic Helm, verification)
```

Release tags follow `prod-M.D.YYYY` or `prod-M.D.YYYY-HHMM` with a valid 24-hour timestamp and must reference the current remote `main` commit. The release image is published to the GitLab Container Registry, resolved to an immutable digest, and deployed through the configured generic Helm Chart. See [GitLab CI/CD](docs/ci-cd.md).

## Deployment prerequisites

The first release requires:

- a Ready K3s cluster;
- an exact generic Helm Chart reference and version;
- a restricted, namespace-scoped kubeconfig;
- separate existing runtime and migration PostgreSQL Secrets;
- a Kubernetes image pull Secret;
- public and per-node application URLs;
- protected, environment-scoped GitLab CI/CD variables.

The complete variable table is in [GitLab CI/CD variables](docs/ci-cd-variables.md). Deployment begins after the platform handoff values are configured.

## Observability

The application exposes `/metrics` with HTTP, status-code, latency, cache, provider, database, and build-information metrics. GitLab variables independently enable the Helm-managed ServiceMonitor, application PrometheusRule, and dashboard ConfigMap handoff. Prometheus discovery and the Grafana dashboard sidecar are infrastructure-managed; the application Pipeline never edits Prometheus configuration or calls the Grafana API.

Source-controlled monitoring includes recording rules, operational alerts, availability SLO burn-rate alerts, latency measurements and thresholds, and one Grafana application dashboard. Platform monitoring is supplied by the infrastructures project. See [Application observability](docs/observability.md).

## Status

| Capability | Status |
| --- | --- |
| Application source | Ready |
| Tests | Ready |
| Docker build | Ready |
| GitLab main Pipeline | Ready |
| Release image publication | Protected timestamped tags publish immutable images |
| Generic Helm integration | Ready |
| Kubernetes deployment | Three Stage replicas through protected release tags |
| Application monitoring | Helm-managed application resources |

## Known limitations

- NodePort access does not provide TLS by itself; TLS termination must be supplied by the platform or an upstream endpoint.
- Deployment depends on the generic Helm Chart published by the infrastructures project.
- Deployment variables must be configured before the first protected release.
- Distributed tracing and centralized log aggregation are not included.
- Source-controlled SLO burn alerts currently cover availability; latency is exposed through histograms, dashboard queries, and the high-latency operational alert.
- The deploy Runner requires outbound access to Alpine package repositories, the Helm distribution endpoint, and the Kubernetes binary endpoint.
