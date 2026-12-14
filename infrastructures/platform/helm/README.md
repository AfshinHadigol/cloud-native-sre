# Helm application delivery

This directory owns reusable application delivery Charts. `generic-application` version `0.1.3` can be published to an operator-owned OCI repository such as `oci://registry.example:5050/portfolio/charts/generic-application` and consumed by exact version.

Helm `v4.1.3` is materialized under ignored `.runtime/` only after its Linux amd64 archive matches SHA-256 `02ce9722d541238f81459938b84cf47df2fdf1187493b4bfb2346754d82a4700`. Packaging normalizes Chart source timestamps to `2000-01-01 UTC`, making the archive reproducible across Controller and the repository workspace. Verification output belongs under ignored `.runtime/stage/verification/`.

The persistent Chart consumer identity has only `read_registry`. Publication uses a controlled, revocable publisher credential. Credentials are materialized with mode `0600` and never appear in Chart source, rendered manifests, evidence, or command output.
