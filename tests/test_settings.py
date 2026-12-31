import pytest
from pydantic import ValidationError

from app.config import ENVIRONMENTS, get_app_settings
from app.settings.app_env_types import AppEnvTypes
from app.settings.production_settings import ProdAppSettings
from app.settings.test_settings import TestAppSettings


@pytest.fixture(autouse=True)
def _clean_environment(monkeypatch):
    for name in ("PUBLIC_BASE_IRI", "RULES_MODULE", "RULES_USE_DEFAULTS"):
        monkeypatch.delenv(name, raising=False)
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
