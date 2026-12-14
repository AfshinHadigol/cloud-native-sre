import pytest

from ip_country_api.database.migration_config import (
    MigrationConfigurationError,
    get_migration_database_url,
)

pytestmark = pytest.mark.unit


def test_plain_postgresql_url_is_normalized_for_psycopg() -> None:
    result = get_migration_database_url(
        {"DATABASE_URL": "postgresql://migration-user:placeholder@database/migrations"}
    )

    assert result == "postgresql+psycopg://migration-user:placeholder@database/migrations"


def test_psycopg_url_is_preserved() -> None:
    database_url = "postgresql+psycopg://migration-user:placeholder@database/migrations"

    assert get_migration_database_url({"DATABASE_URL": database_url}) == database_url


@pytest.mark.parametrize("environment", [{}, {"DATABASE_URL": ""}, {"DATABASE_URL": "  "}])
def test_missing_database_url_has_database_specific_error(
    environment: dict[str, str],
) -> None:
    with pytest.raises(
        MigrationConfigurationError,
        match="DATABASE_URL is required for database migrations",
    ):
        get_migration_database_url(environment)


def test_invalid_database_url_does_not_leak_credential() -> None:
    sensitive_value = "migration-value-must-not-leak"

    with pytest.raises(MigrationConfigurationError) as error:
        get_migration_database_url(
            {"DATABASE_URL": f"mysql://migration-user:{sensitive_value}@database/migrations"}
        )

    assert sensitive_value not in str(error.value)
