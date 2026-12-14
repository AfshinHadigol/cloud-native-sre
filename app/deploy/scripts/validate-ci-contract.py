#!/usr/bin/env python3
"""Validate the two-stage GitLab release contract and its static gates."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CI_PATH = ROOT / ".gitlab-ci.yml"
TAG_EXPRESSION = (
    r"^prod-(0?[1-9]|1[0-2])\."
    r"(0?[1-9]|[12][0-9]|3[01])\."
    r"[0-9]{4}(-([01][0-9]|2[0-3])[0-5][0-9])?$"
)
RELEASE_RULE_LOCATIONS = ("workflow", "build_validate", "build_image", "deploy")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate_tag_expression() -> None:
    pattern = re.compile(TAG_EXPRESSION)
    valid = (
        "prod-7.21.2026",
        "prod-7.21.2026-1132",
        "prod-12.31.2026-2359",
    )
    invalid = (
        "prod-7.21.2026-2400",
        "prod-7.21.2026-1260",
        "prod-7.21.2026-932",
        "prod-7.21.2026-11:32",
        "Prod-7.21.2026",
        "production-7.21.2026",
    )
    require(all(pattern.fullmatch(tag) for tag in valid), "valid release tag rejected")
    require(not any(pattern.fullmatch(tag) for tag in invalid), "invalid release tag accepted")


def _top_level_section(text: str, name: str) -> str:
    match = re.search(rf"(?m)^{re.escape(name)}:\s*$", text)
    require(match is not None, f"{name}: top-level CI section is missing")
    next_section = re.search(r"(?m)^[A-Za-z_][A-Za-z0-9_-]*:\s*$", text[match.end() :])
    end = match.end() + next_section.start() if next_section else len(text)
    return text[match.start() : end]


def _normalized_regex(value: str) -> str:
    return re.sub(r"\s+", "", value)


def _validate_release_rule(text: str, location: str) -> None:
    section = _top_level_section(text, location)
    conditions = re.findall(r"(?m)^\s+- if:\s*['\"](.+?)['\"]\s*$", section)
    tag_conditions = [condition for condition in conditions if "$CI_COMMIT_TAG" in condition]
    require(len(tag_conditions) == 1, f"{location}: expected exactly one production Tag rule")
    condition = tag_conditions[0]
    expression = re.search(r"\$CI_COMMIT_TAG\s*=~\s*/(.+?)/", condition)
    require(expression is not None, f"{location}: production Tag regex is missing")
    require(
        _normalized_regex(expression.group(1)) == _normalized_regex(TAG_EXPRESSION),
        f"{location}: production Tag regex does not match the canonical contract",
    )
    require(
        re.search(r'\$CI_COMMIT_REF_PROTECTED\s*==\s*"true"', condition) is not None,
        f"{location}: production Tag rule does not require a protected ref",
    )


def planned_jobs(ref: str, pipeline_source: str, protected: bool) -> set[str]:
    """Return the jobs admitted by the source-controlled CI contract."""

    if ref == "main" and pipeline_source in {"push", "web"}:
        return {"build_validate", "build_image"}
    if protected and re.fullmatch(TAG_EXPRESSION, ref):
        return {"build_validate", "build_image", "deploy"}
    return set()


def validate_ci_source(text: str | None = None) -> None:
    text = text if text is not None else CI_PATH.read_text(encoding="utf-8")
    require("stages:\n  - build\n  - deploy\n" in text, "Pipeline stages are not build/deploy")

    top_level_keys = set(re.findall(r"(?m)^([a-zA-Z_][a-zA-Z0-9_-]*):(?:\s|$)", text))
    jobs = top_level_keys - {"stages", "workflow", "variables", "default"}
    require(jobs == {"build_validate", "build_image", "deploy"}, "unexpected CI job set")
    for location in RELEASE_RULE_LOCATIONS:
        _validate_release_rule(text, location)

    workflow_source = _top_level_section(text, "workflow")
    require(
        '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == "main"' in workflow_source,
        "workflow: main push rule is missing",
    )
    require(
        '$CI_PIPELINE_SOURCE == "web" && $CI_COMMIT_BRANCH == "main"' in workflow_source,
        "workflow: main web rule is missing",
    )
    for job in ("build_validate", "build_image"):
        require(
            '$CI_COMMIT_BRANCH == "main"' in _top_level_section(text, job),
            f"{job}: main build-only rule is missing",
        )
    deploy_rules = _top_level_section(text, "deploy").split("environment:", 1)[0]
    require("CI_COMMIT_BRANCH" not in deploy_rules, "deploy: main must not create a deploy job")
    require("CI_PIPELINE_SOURCE" not in deploy_rules, "deploy: must remain Tag-only")

    require("needs:\n    - job: build_validate" in text, "build_image must need build_validate")
    require('CI_COMMIT_REF_PROTECTED == "true"' in text, "protected release gate missing")
    require("git ls-remote origin refs/heads/main" in text, "remote main lookup missing")
    require('"$remote_main" = "$CI_COMMIT_SHA"' in text, "remote main equality gate missing")
    require('if [ -n "${CI_COMMIT_TAG:-}" ]; then' in text, "tag-only publication gate missing")

    tag_gate = text.index('if [ -n "${CI_COMMIT_TAG:-}" ]; then')
    registry_login = text.index('docker login "$CI_REGISTRY"')
    require(registry_login > tag_gate, "Registry login must be inside the tag-only gate")
    require("printf '%s' \"$CI_REGISTRY_PASSWORD\" |" in text, "stdin Registry login missing")
    require('docker push "$release_ref"' in text, "release image push missing")
    require('docker push "$sha_ref"' in text, "source image push missing")
    require('IMAGE_REFERENCE="$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"' in text, "digest image missing")

    dotenv_fields = set(re.findall(r"printf '([A-Z_]+)=%s\\n'", text))
    allowed_fields = {
        "RELEASE_TAG",
        "SOURCE_COMMIT",
        "IMAGE_REPOSITORY",
        "IMAGE_DIGEST",
        "IMAGE_REFERENCE",
        "PIPELINE_ID",
    }
    require(dotenv_fields == allowed_fields, "release.env fields do not match the allow-list")

    require(
        'name: "$DEPLOY_ENVIRONMENT"\n    url: "$APP_PUBLIC_URL"' in text,
        "environment contract missing",
    )
    deploy_source = text[text.index("deploy:\n") :]
    require("RUNTIME_DATABASE_SECRET" in deploy_source, "runtime database Secret variable missing")
    require(
        "MIGRATION_DATABASE_SECRET" in deploy_source, "migration database Secret variable missing"
    )
    require("TRUSTED_HOSTS" in deploy_source, "trusted Host variable missing")
    require("DATABASE_URL" not in deploy_source, "DATABASE_URL must not be a deploy variable")
    require("oci://*/generic-application" in deploy_source, "published Chart name gate missing")
    require(
        'grep -Fx "name: generic-application"' in deploy_source, "Chart metadata name gate missing"
    )
    require('--set-string "image.digest=$IMAGE_DIGEST"' in text, "Helm digest override missing")
    require("kubectl set image" not in text, "mutable kubectl image deployment is forbidden")


def main() -> int:
    validate_tag_expression()
    validate_ci_source()
    print("GitLab CI workflow, release gates, and immutable image contract are valid")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ValueError as error:
        raise SystemExit(f"CI contract validation failed: {error}") from None
