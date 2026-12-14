import re
from functools import lru_cache
from ipaddress import ip_address
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

LOCAL_TRUSTED_HOSTS = ("localhost", "127.0.0.1")
HOSTNAME_LABEL_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def default_trusted_hosts() -> list[str]:
    return list(LOCAL_TRUSTED_HOSTS)


def parse_trusted_hosts(value: object) -> list[str]:
    """Parse an explicit allow-list or the Stage-only unrestricted wildcard."""

    if isinstance(value, str):
        raw_entries = value.split(",")
    elif isinstance(value, list | tuple):
        raw_entries = list(value)
    else:
        raise ValueError("TRUSTED_HOSTS must be a comma-separated list")
    if not raw_entries or any(
        not isinstance(entry, str) or not entry.strip() for entry in raw_entries
    ):
        raise ValueError("TRUSTED_HOSTS must not contain empty entries")
    if len(raw_entries) == 1 and raw_entries[0].strip() == "*":
        return ["*"]

    normalized: list[str] = []
    for raw_entry in raw_entries:
        host = raw_entry.strip().lower()
        if "*" in host:
            raise ValueError("TRUSTED_HOSTS wildcard must be the only configured entry")
        try:
            host = str(ip_address(host))
        except ValueError:
            host = host.rstrip(".")
            if not host or ":" in host:
                raise ValueError("TRUSTED_HOSTS entries must not include ports") from None
            if len(host) > 253 or any(
                not HOSTNAME_LABEL_PATTERN.fullmatch(label) for label in host.split(".")
            ):
                raise ValueError("TRUSTED_HOSTS contains an invalid hostname") from None
        if host not in normalized:
            normalized.append(host)
    return normalized


class Settings(BaseSettings):
    """Environment-only runtime configuration.

    Database and provider credentials intentionally have no fallback values.
    """

    model_config = SettingsConfigDict(
        env_file=None,
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "IP Country API"
    app_env: str = "production"
    app_version: str = "0.1.0"
    app_host: str = "127.0.0.1"
    app_port: int = Field(default=8080, ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_format: Literal["json", "console"] = "json"

    database_url: SecretStr
    database_pool_size: int = Field(default=5, ge=1, le=100)
    database_max_overflow: int = Field(default=5, ge=0, le=100)
    database_pool_timeout_seconds: float = Field(default=5.0, gt=0, le=60)
    database_connect_timeout_seconds: int = Field(default=5, gt=0, le=60)

    geoip_provider: Literal["fake", "ipinfo"] = "ipinfo"
    geoip_provider_base_url: str = "https://api.ipinfo.io"
    ipinfo_token: SecretStr | None = None
    geoip_provider_timeout_seconds: float = Field(default=3.0, gt=0, le=30)
    geoip_provider_max_retries: int = Field(default=2, ge=0, le=5)
    geoip_cache_ttl_seconds: int = Field(default=2_592_000, ge=60, le=31_536_000)

    metrics_enabled: bool = True
    cors_allowed_origins: list[str] = Field(default_factory=list)
    trusted_hosts: Annotated[list[str], NoDecode] = Field(default_factory=default_trusted_hosts)

    @field_validator("trusted_hosts", mode="before")
    @classmethod
    def validate_trusted_hosts(cls, value: object) -> list[str]:
        return parse_trusted_hosts(value)

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        url = value.get_secret_value()
        if not url.startswith(("postgresql+psycopg://", "postgresql://")):
            raise ValueError("DATABASE_URL must use PostgreSQL with psycopg")
        return value

    @model_validator(mode="after")
    def require_ipinfo_token(self) -> "Settings":
        if self.geoip_provider == "ipinfo" and (
            self.ipinfo_token is None or not self.ipinfo_token.get_secret_value().strip()
        ):
            raise ValueError("IPINFO_TOKEN is required when GEOIP_PROVIDER=ipinfo")
        if self.app_env == "production" and self.geoip_provider == "fake":
            raise ValueError("the fake provider cannot be enabled in production")
        return self

    @field_validator("geoip_provider_base_url")
    @classmethod
    def validate_provider_url(cls, value: str) -> str:
        if not value.startswith(("https://", "http://localhost", "http://127.0.0.1")):
            raise ValueError("provider URL must use HTTPS (except local test endpoints)")
        return value.rstrip("/")

    def public_summary(self) -> dict[str, str | int | float | bool]:
        return {
            "app_name": self.app_name,
            "app_env": self.app_env,
            "app_version": self.app_version,
            "log_level": self.log_level,
            "log_format": self.log_format,
            "geoip_provider": self.geoip_provider,
            "provider_timeout_seconds": self.geoip_provider_timeout_seconds,
            "provider_max_retries": self.geoip_provider_max_retries,
            "cache_ttl_seconds": self.geoip_cache_ttl_seconds,
            "metrics_enabled": self.metrics_enabled,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
