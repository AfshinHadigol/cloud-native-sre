# Architecture

## Components

The application is a Python 3.12 FastAPI service with these components:

- API routes for lookups, liveness, readiness, and metrics;
- domain validation and cache-aside orchestration;
- a PostgreSQL repository built with SQLAlchemy and psycopg;
- an IPinfo HTTP provider for cache misses;
- Alembic schema management;
- Prometheus metrics and structured application logs;
- a static browser interface served by the application.

FastAPI listens on container port `8080`. K3s runs one or more replicas behind a Kubernetes Service.

## Runtime flow

```mermaid
flowchart LR
    Client[Client] --> Service[K3s Service]
    Service --> API[FastAPI replicas]
    API --> Cache[(PostgreSQL cache)]
    Cache -->|cache hit| API
    API -->|cache miss| IPinfo[IPinfo]
    IPinfo --> API
    API --> Metrics["/metrics"]
    Metrics --> Monitor[ServiceMonitor]
    Monitor --> Prometheus[Prometheus]
    Prometheus --> Grafana[Grafana]
    Prometheus --> Alertmanager[Alertmanager]
```

`POST /api/v1/lookups` validates and normalizes the requested IP address before it reaches `IPLookupService`. The service returns a non-expired PostgreSQL record when one exists. Otherwise it queries IPinfo, persists the normalized country result with an expiry, and returns the provider response.

The cache table uses PostgreSQL `inet` for the address primary key and an index on expiry time. Upsert behavior allows concurrent requests for the same address to converge on one record.

## Health and metrics

- `GET /health/live` confirms that the application process is serving requests.
- `GET /health/ready` checks database connectivity and the required schema.
- `GET /metrics` returns Prometheus exposition data.

Liveness does not depend on PostgreSQL. Readiness remains unsuccessful until both the database and application schema are available.

## Security boundaries

Runtime configuration is environment-only. The existing `ip-country-database` Secret supplies the Deployment database identity. A generated application configuration Secret supplies `GEOIP_PROVIDER`, `IPINFO_TOKEN`, and the non-secret `TRUSTED_HOSTS` policy; it contains no database credential. The Alembic hook imports the separate `ip-country-database-migration` Secret, and the Deployment never receives that identity. Secret values have no production fallback and are not embedded in the image. The fake provider is rejected when `APP_ENV=production`.

`TrustedHostMiddleware` accepts a normalized comma-separated list or the exact sole value `*`.
Empty entries, ports, malformed hostnames, and mixed wildcard/list policies are rejected. Stage
deliberately uses wildcard mode so Pod-target Prometheus scrapes and public NodePort clients can
retain their natural Host headers. Kubernetes health checks still send the stable HTTP header
`Host: localhost`. Production must replace the Stage wildcard with explicit Service and public
DNS names.

Alembic uses a database-only configuration path: the migration Job supplies only
`DATABASE_URL` from `ip-country-database-migration`, and migration startup does not
initialize provider, HTTP, metrics, cache, or complete runtime settings. The running API
initializes the complete runtime settings and therefore still requires the configured IPinfo
token. Runtime and migration database identities remain separate.

The container runs as UID/GID `10001:10001`, drops the need for a writable root filesystem, and uses `/tmp` as its writable runtime location.

## Ownership boundaries

The app project owns application source, tests, schema migrations, container construction, runtime-value requirements, and application observability sources.

The infrastructures project owns K3s, PostgreSQL availability, the namespace-scoped deploy identity, image-pull access, platform monitoring, and the generic Helm Chart. GitLab CI/CD joins these boundaries by publishing an immutable application image and passing validated runtime values to the exact Chart version.

See [Deployment contract](deployment-contract.md) for the cross-project interface.
