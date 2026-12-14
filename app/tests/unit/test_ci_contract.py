from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.unit


@pytest.fixture(scope="module")
def ci_contract() -> ModuleType:
    path = Path(__file__).resolve().parents[2] / "deploy" / "scripts" / "validate-ci-contract.py"
    specification = importlib.util.spec_from_file_location("validate_ci_contract", path)
    assert specification and specification.loader
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "tag",
    ["prod-7.21.2026", "prod-7.21.2026-1132", "prod-12.31.2026-2359"],
)
def test_valid_protected_release_tags_plan_all_jobs(ci_contract: ModuleType, tag: str) -> None:
    assert ci_contract.planned_jobs(tag, "push", True) == {
        "build_validate",
        "build_image",
        "deploy",
    }


@pytest.mark.parametrize(
    "tag",
    [
        "prod-7.21.2026-2400",
        "prod-7.21.2026-1260",
        "prod-7.21.2026-932",
        "prod-7.21.2026-11:32",
        "unrelated-tag",
    ],
)
def test_invalid_release_tags_plan_no_jobs(ci_contract: ModuleType, tag: str) -> None:
    assert ci_contract.planned_jobs(tag, "push", True) == set()


def test_unprotected_production_tag_plans_no_jobs(ci_contract: ModuleType) -> None:
    assert ci_contract.planned_jobs("prod-7.21.2026-1132", "push", False) == set()


@pytest.mark.parametrize("source", ["push", "web"])
def test_main_pipeline_is_build_only(ci_contract: ModuleType, source: str) -> None:
    assert ci_contract.planned_jobs("main", source, False) == {"build_validate", "build_image"}


@pytest.mark.parametrize("ref", ["feature/example", "unrelated-tag"])
def test_unrelated_refs_plan_no_jobs(ci_contract: ModuleType, ref: str) -> None:
    assert ci_contract.planned_jobs(ref, "push", False) == set()


def test_actual_ci_source_uses_one_normalized_contract_per_location(
    ci_contract: ModuleType,
) -> None:
    ci_contract.validate_ci_source()


def test_validator_reports_the_mismatched_location(ci_contract: ModuleType) -> None:
    source = ci_contract.CI_PATH.read_text().replace(
        ci_contract.TAG_EXPRESSION,
        r"^prod-[0-9]+$",
        1,
    )
    with pytest.raises(ValueError, match="workflow: production Tag regex"):
        ci_contract.validate_ci_source(source)
