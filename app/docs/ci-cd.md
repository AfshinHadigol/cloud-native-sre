# GitLab CI/CD

## Pipeline model

The Pipeline has two stages and three jobs:

```text
build
├── build_validate
└── build_image

deploy
└── deploy
```

`workflow: rules` creates pipelines only for:

- pushes to `main`;
- manual web pipelines on `main`;
- protected tags matching the release format.

Merge requests and arbitrary branches do not create application pipelines.

## Main flow

```text
main push
└── build_validate
    └── build_image without Registry push
```

`build_validate` performs lock validation, frozen installation, Ruff formatting and linting, mypy, unit/API tests, PostgreSQL integration tests, Alembic upgrade and drift checks, monitoring-source checks, Dockerfile-source checks, and script syntax checks.

`build_image` builds the container, verifies its user, port, OCI labels, embedded environment, filesystem, an allowed liveness Host, and rejection of an untrusted Host, then deletes the local image. The tag-only publication block is not entered on `main`, and no deploy job is present.

## Protected release flow

```text
protected prod-* tag
└── build_validate
    └── build_image and Registry push
        └── deploy through generic Helm
            └── deployment verification
```

The accepted tag expression is:

```text
^prod-(0?[1-9]|1[0-2])\.(0?[1-9]|[12][0-9]|3[01])\.[0-9]{4}(-([01][0-9]|2[0-3])[0-5][0-9])?$
```

Examples include `prod-7.21.2026`, `prod-7.21.2026-1132`, and `prod-12.31.2026-2359`. The optional timestamp is zero-padded HHMM in 24-hour time. A release tag must be protected, and its commit must equal the current remote `main` commit. Publication stops before Registry authentication when either condition is false.

## Immutable image publication

GitLab injects `CI_REGISTRY`, `CI_REGISTRY_IMAGE`, `CI_REGISTRY_USER`, and the job-scoped `CI_REGISTRY_PASSWORD`. The build job logs in with password input over stdin and publishes:

- `$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG`;
- `$CI_REGISTRY_IMAGE:sha-$CI_COMMIT_SHORT_SHA`.

It resolves the pushed manifest digest and creates `release.env`, a short-lived dotenv artifact containing only:

- `RELEASE_TAG`;
- `SOURCE_COMMIT`;
- `IMAGE_REPOSITORY`;
- `IMAGE_DIGEST`;
- `IMAGE_REFERENCE`;
- `PIPELINE_ID`.

The artifact contains no credentials. `IMAGE_REFERENCE` uses the immutable repository-and-digest form.

## Generic Helm deployment

The deploy job runs only for a protected matching tag. It validates the [project variable contract](ci-cd-variables.md), exports the restricted File-type kubeconfig, rejects cluster-admin identity, confirms bounded namespace permissions, and authenticates to the configured Helm OCI Registry.

The Deployment imports the existing runtime database Secret, while the Alembic hook imports the separate migration database Secret. GitLab does not supply `DATABASE_URL` for production. The temporary application configuration Secret contains the GeoIP provider selection, IPinfo token, and explicit `TRUSTED_HOSTS` policy. The migration Job receives none of these runtime-only fields.

The job then:

1. pulls `HELM_CHART_REF` at exactly `HELM_CHART_VERSION`;
2. verifies the pulled Chart metadata;
3. renders secret-bearing runtime values under `.runtime/` with mode `0600`;
4. runs atomic `helm upgrade --install` using the immutable image digest;
5. waits for the migration Job and rolling Deployment;
6. verifies the namespace-scoped workload, endpoints, and enabled monitoring resources;
7. deletes all temporary files through the job cleanup trap.

There is no fallback Chart version and `latest` is rejected. See [Deployment contract](deployment-contract.md) for values and verification semantics.

## Verification

The deploy job verifies Helm status, available replicas, image digest, release metadata, Pod readiness and anti-affinity, Service type, optional NodePort, stable `Host: localhost` probe headers, and liveness/readiness on every comma-separated URL in `APP_NODE_URLS`. Natural NodePort Hosts must be trusted and an explicit untrusted Host must return HTTP 400. It uses `APP_LOOKUP_TEST_IP` to confirm a database-backed cache hit. When enabled, it also verifies the application-namespace ServiceMonitor, PrometheusRule, and Grafana dashboard ConfigMap.

Platform health outside the application namespace remains the responsibility of the infrastructures project.

The deploy Runner requires outbound access to Alpine package repositories, the Helm distribution endpoint, and the Kubernetes binary endpoint. This is a current operational prerequisite for installing the pinned deployment clients used by the job.
