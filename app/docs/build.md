# Build

## Python dependency graph

Dependency management has three source-controlled layers:

```text
pyproject.toml
└── declares direct runtime dependencies and the development group
    └── uv.lock pins the resolved dependency graph and package hashes
        └── uv sync --frozen --all-groups installs exactly that graph
```

CI installs the source-controlled uv version, validates the lock with `uv lock --check`, and refuses to update dependency resolution during a job. The container builder uses `uv sync --frozen --no-dev` to install only runtime dependencies and the application package.

Run the dependency checks locally:

```sh
uv lock --check
uv sync --frozen --all-groups
```

## Reproducible inputs

The `Reproducible build inputs` section in `.gitlab-ci.yml` pins:

- Python `3.12.13-slim-bookworm` by manifest digest;
- PostgreSQL `18.4-bookworm` by manifest digest;
- Docker CLI `29.6.2-cli` by manifest digest;
- Alpine `3.23.3` by manifest digest;
- uv `0.11.20`;
- Helm `v3.21.3` and its archive checksum;
- kubectl `v1.36.2` and its binary checksum.

The Dockerfile builder and runtime stages use the same pinned Python manifest. Version pins are reviewable source inputs rather than hidden project settings.

## Test dependency services

`build_validate` starts a disposable PostgreSQL service container for integration tests. The job defines:

- `CI_TEST_POSTGRES_DB`;
- `CI_TEST_POSTGRES_USER`;
- `CI_TEST_POSTGRES_PASSWORD`.

`CI_TEST_POSTGRES_PASSWORD` is an explicit disposable test credential. It exists only inside the CI job, protects no production data, is unrelated to the runtime database, and disappears with the service container.

The integration flow waits for PostgreSQL, applies Alembic to `head`, runs `alembic check`, and executes tests that cover schema readiness, cache persistence, expiry refresh, concurrent upserts, and address round trips.

## Container build

The repository root is the Docker build context. The multi-stage `Dockerfile` receives:

- `UV_VERSION` for the builder tool;
- `APP_VERSION` for application and OCI version identity;
- `OCI_SOURCE` for the project URL;
- `OCI_REVISION` for the source commit.

The image declares OCI title, description, source, revision, and version labels. The runtime stage contains the virtual environment, `alembic.ini`, and migrations; it runs as UID/GID `10001:10001` and exposes port `8080`.

The container contract verifies:

- the non-root user;
- the exposed port;
- OCI revision and version labels;
- absence of embedded runtime credentials and dotenv files;
- operation with a read-only root filesystem and restricted capabilities;
- successful liveness/readiness requests with an allowed Host;
- HTTP 400 for an untrusted Host;
- cleanup of the local test image.

## Image locations

On `main`, Docker creates a temporary local image tagged for contract validation. The image is not authenticated to or pushed into the Registry and is deleted after the job.

For a protected release tag, the same validated build is published to the GitLab Container Registry as:

```text
$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG
$CI_REGISTRY_IMAGE:sha-$CI_COMMIT_SHORT_SHA
```

The job resolves the Registry manifest to `IMAGE_DIGEST`. Kubernetes deploys `$CI_REGISTRY_IMAGE@$IMAGE_DIGEST`; release and commit tags remain traceability labels rather than deployment identity.

GitLab injects `CI_REGISTRY`, `CI_REGISTRY_IMAGE`, `CI_REGISTRY_USER`, and the job-scoped `CI_REGISTRY_PASSWORD`. They are predefined variables, not committed or manually configured project secrets. Publication authenticates without exposing the password:

```sh
printf '%s' "$CI_REGISTRY_PASSWORD" |
  docker login "$CI_REGISTRY" \
    --username "$CI_REGISTRY_USER" \
    --password-stdin
```

These credentials can publish only the current project image. Kubernetes uses a separate infrastructure-owned pull Secret.

See [GitLab CI/CD](ci-cd.md) for release gating and [Deployment contract](deployment-contract.md) for runtime consumption.
