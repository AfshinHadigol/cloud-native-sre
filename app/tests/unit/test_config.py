import pytest
from pydantic import SecretStr, ValidationError

from ip_country_api.config import Settings, get_settings, parse_trusted_hosts

pytestmark = pytest.mark.unit


def test_trusted_hosts_have_safe_local_defaults() -> None:
    settings = Settings(
        app_env="development",
        database_url=SecretStr("postgresql+psycopg://localhost/test"),
        geoip_provider="fake",
    )

    assert settings.trusted_hosts == ["localhost", "127.0.0.1"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("api.example.test", ["api.example.test"]),
        (
            " localhost, ip-country-api.ip-country-api.svc.cluster.local ,192.0.2.10 ",
            ["localhost", "ip-country-api.ip-country-api.svc.cluster.local", "192.0.2.10"],
        ),
        ("API.EXAMPLE.TEST,api.example.test", ["api.example.test"]),
        ("2001:db8::10", ["2001:db8::10"]),
    ],
)
def test_trusted_hosts_parse_and_normalize(raw: str, expected: list[str]) -> None:
    assert parse_trusted_hosts(raw) == expected


def test_trusted_hosts_accept_stage_wildcard_as_the_only_entry() -> None:
    assert parse_trusted_hosts("*") == ["*"]


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("", "empty entries"),
        ("localhost,,service", "empty entries"),
        ("localhost,*", "only configured entry"),
        ("*.example.test", "only configured entry"),
        ("example.test:30080", "must not include ports"),
        ("https://example.test", "must not include ports"),
        ("bad_host", "invalid hostname"),
    ],
)
def test_trusted_hosts_reject_invalid_policy(raw: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_trusted_hosts(raw)


def test_settings_read_comma_separated_trusted_hosts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://localhost/test")
    monkeypatch.setenv("GEOIP_PROVIDER", "fake")
    monkeypatch.setenv("TRUSTED_HOSTS", "localhost,service.namespace.svc,192.0.2.20")

    settings = Settings()

    assert settings.trusted_hosts == ["localhost", "service.namespace.svc", "192.0.2.20"]


def test_fake_provider_needs_no_token_outside_production() -> None:
    settings = Settings(
        app_env="development",
        database_url=SecretStr("postgresql+psycopg://localhost/test"),
        geoip_provider="fake",
    )
    assert settings.ipinfo_token is None


def test_fake_provider_is_rejected_in_production() -> None:
    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            database_url=SecretStr("postgresql+psycopg://localhost/test"),
            geoip_provider="fake",
        )


def test_ipinfo_requires_token() -> None:
    with pytest.raises(ValidationError):
        Settings(
            app_env="development",
            database_url=SecretStr("postgresql+psycopg://localhost/test"),
            geoip_provider="ipinfo",
        )


def test_runtime_environment_still_requires_ipinfo_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    get_settings.cache_clear()
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://runtime@database/application")
    monkeypatch.setenv("GEOIP_PROVIDER", "ipinfo")
    monkeypatch.delenv("IPINFO_TOKEN", raising=False)

    with pytest.raises(ValidationError, match="IPINFO_TOKEN is required"):
        get_settings()

    get_settings.cache_clear()
