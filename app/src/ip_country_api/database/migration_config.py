import os
from collections.abc import Mapping


class MigrationConfigurationError(RuntimeError):
    """Raised when the database-only migration configuration is invalid."""


def get_migration_database_url(environment: Mapping[str, str] | None = None) -> str:
    """Return the psycopg URL required by Alembic without loading runtime settings."""

    source = os.environ if environment is None else environment
    database_url = source.get("DATABASE_URL", "").strip()
    if not database_url:
        raise MigrationConfigurationError("DATABASE_URL is required for database migrations")
    if not database_url.startswith(("postgresql+psycopg://", "postgresql://")):
        raise MigrationConfigurationError(
            "DATABASE_URL must use PostgreSQL with psycopg for database migrations"
        )
    if database_url.startswith("postgresql://"):
        return database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return database_url
