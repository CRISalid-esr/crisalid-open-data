import pytest
from pydantic import ValidationError

from app.config import ENVIRONMENTS, get_app_settings
from app.settings.app_env_types import AppEnvTypes
from app.settings.production_settings import ProdAppSettings
from app.settings.test_settings import TestAppSettings

ADDRESSES = {
    "GRAPHQL_URL": "http://localhost:4000/graphql",
    "STORE_QUERY_URL": "http://localhost:7878/query",
    "STORE_GRAPH_URL": "http://localhost:7878/store",
}

BROKER = {
    "AMQP_HOST": "localhost", "AMQP_PORT": "5673", "AMQP_USER": "reader",
    "AMQP_PASSWORD": "SECRET-PASSWORD",
}


@pytest.fixture(autouse=True)
def _clean_environment(monkeypatch):
    for name in (
            "PUBLIC_BASE_IRI", "RULES_MODULE", "RULES_USE_DEFAULTS", "GRAPHQL_API_KEY",
            "HEALTH_PORT", *BROKER
    ):
        monkeypatch.delenv(name, raising=False)
    for name, value in ADDRESSES.items():
        monkeypatch.setenv(name, value)
    get_app_settings.cache_clear()
    yield
    get_app_settings.cache_clear()


def test_environment_is_selected_by_app_env(monkeypatch):
    monkeypatch.setenv("APP_ENV", "TEST")
    assert isinstance(get_app_settings(), TestAppSettings)
    assert set(ENVIRONMENTS) == set(AppEnvTypes)


def test_missing_base_is_refused_and_named():
    with pytest.raises(ValidationError, match="PUBLIC_BASE_IRI"):
        ProdAppSettings()


@pytest.mark.parametrize("base", [
    "", "/data", "data.example.org", "ftp://data.example.org", "https://",
    "https:///path", "https://data.example.org?a=b", "https://data.example.org/#x",
    "https://data.example.org/a b",
])
def test_invalid_base_is_refused_and_named(monkeypatch, base):
    monkeypatch.setenv("PUBLIC_BASE_IRI", base)
    with pytest.raises(ValidationError, match="PUBLIC_BASE_IRI"):
        ProdAppSettings()


@pytest.mark.parametrize("base", ["https://data.example.org/lod", "https://data.example.org/lod/"])
def test_trailing_slash_is_removed(monkeypatch, base):
    monkeypatch.setenv("PUBLIC_BASE_IRI", base)
    assert ProdAppSettings().public_base_iri == "https://data.example.org/lod"


def test_rules_settings(monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_IRI", "https://data.example.org")
    settings = ProdAppSettings()
    assert settings.rules_module is None
    assert settings.rules_use_defaults is True
    monkeypatch.setenv("RULES_MODULE", "my_institution.rules")
    monkeypatch.setenv("RULES_USE_DEFAULTS", "false")
    settings = ProdAppSettings()
    assert settings.rules_module == "my_institution.rules"
    assert settings.rules_use_defaults is False


def test_empty_rules_module_means_none(monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_IRI", "https://data.example.org")
    monkeypatch.setenv("RULES_MODULE", "")
    assert ProdAppSettings().rules_module is None


@pytest.mark.parametrize("name", ADDRESSES)
def test_missing_or_invalid_address_is_refused_and_named(monkeypatch, name):
    monkeypatch.setenv("PUBLIC_BASE_IRI", "https://data.example.org")
    ProdAppSettings()
    monkeypatch.setenv(name, "localhost")
    with pytest.raises(ValidationError, match=name):
        ProdAppSettings()
    monkeypatch.delenv(name)
    with pytest.raises(ValidationError, match=name):
        ProdAppSettings()


def test_api_key_is_never_shown(monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_IRI", "https://data.example.org")
    monkeypatch.setenv("GRAPHQL_API_KEY", "SECRET-KEY")
    settings = ProdAppSettings()
    assert settings.graphql_api_key.get_secret_value() == "SECRET-KEY"
    assert "SECRET" not in f"{settings} {settings!r} {settings.model_dump_json()}"
    # The error about another setting must not show it either
    monkeypatch.delenv("STORE_QUERY_URL")
    with pytest.raises(ValidationError) as caught:
        ProdAppSettings()
    assert "SECRET" not in str(caught.value)


@pytest.mark.parametrize("value", [None, "", " "])
def test_api_key_is_optional(monkeypatch, value):
    monkeypatch.setenv("PUBLIC_BASE_IRI", "https://data.example.org")
    if value is not None:
        monkeypatch.setenv("GRAPHQL_API_KEY", value)
    assert ProdAppSettings().graphql_api_key is None


@pytest.mark.parametrize("value", [None, "", " "])
def test_broker_is_optional(monkeypatch, value):
    monkeypatch.setenv("PUBLIC_BASE_IRI", "https://data.example.org")
    for name in BROKER if value is not None else ():
        monkeypatch.setenv(name, value)
    settings = ProdAppSettings()
    assert settings.missing_broker_settings == ("AMQP_HOST", "AMQP_USER", "AMQP_PASSWORD")
    assert settings.amqp_port == 5672


def test_broker_settings(monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_IRI", "https://data.example.org")
    for name, value in BROKER.items():
        monkeypatch.setenv(name, value)
    settings = ProdAppSettings()
    assert settings.missing_broker_settings == ()
    assert (settings.amqp_host, settings.amqp_port) == ("localhost", 5673)
    assert settings.amqp_password.get_secret_value() == "SECRET-PASSWORD"
    assert "SECRET" not in f"{settings} {settings!r} {settings.model_dump_json()}"
    monkeypatch.setenv("AMQP_PORT", "none")
    with pytest.raises(ValidationError, match="AMQP_PORT") as caught:
        ProdAppSettings()
    assert "SECRET" not in str(caught.value)


@pytest.mark.parametrize("value, expected", [
    (None, None), ("", None), (" ", None), ("1", 1), ("8080", 8080), ("65535", 65535),
])
def test_health_port(monkeypatch, value, expected):
    monkeypatch.setenv("PUBLIC_BASE_IRI", "https://data.example.org")
    if value is not None:
        monkeypatch.setenv("HEALTH_PORT", value)
    assert ProdAppSettings().health_port == expected


@pytest.mark.parametrize("value", ["0", "65536", "-1", "none"])
def test_invalid_health_port_is_refused_and_named(monkeypatch, value):
    monkeypatch.setenv("PUBLIC_BASE_IRI", "https://data.example.org")
    monkeypatch.setenv("HEALTH_PORT", value)
    with pytest.raises(ValidationError, match="HEALTH_PORT"):
        ProdAppSettings()
