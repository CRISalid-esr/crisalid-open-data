import re
from typing import Optional

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.mapping.iris import normalize_base_iri

_HTTP_URL = re.compile(r"https?://[^\s/]+\S*")


class AppSettings(BaseSettings):
    """
    Settings shared by all environments.

    Each setting is read from the environment variable given by its alias, so that
    validation errors name the variable to fix.
    """
    # Without hide_input_in_errors, a missing setting prints all the others, key included
    model_config = SettingsConfigDict(extra="ignore", hide_input_in_errors=True)

    public_base_iri: str = Field(validation_alias="PUBLIC_BASE_IRI")
    rules_module: Optional[str] = Field(default=None, validation_alias="RULES_MODULE")
    rules_use_defaults: bool = Field(default=True, validation_alias="RULES_USE_DEFAULTS")
    graphql_url: str = Field(validation_alias="GRAPHQL_URL")
    graphql_api_key: Optional[SecretStr] = Field(
        default=None, validation_alias="GRAPHQL_API_KEY"
    )
    store_query_url: str = Field(validation_alias="STORE_QUERY_URL")
    store_graph_url: str = Field(validation_alias="STORE_GRAPH_URL")

    @field_validator("public_base_iri")
    @classmethod
    def _normalize_public_base_iri(cls, value: str) -> str:
        return normalize_base_iri(value)

    @field_validator("graphql_url", "store_query_url", "store_graph_url")
    @classmethod
    def _check_address(cls, value: str) -> str:
        if not _HTTP_URL.fullmatch(value):
            raise ValueError("must be an absolute http or https URL")
        return value

    @field_validator("rules_module")
    @classmethod
    def _blank_module_is_none(cls, value: Optional[str]) -> Optional[str]:
        """Container configurations pass an empty variable for "not configured"."""
        return (value or "").strip() or None

    @field_validator("graphql_api_key")
    @classmethod
    def _blank_key_is_none(cls, value: Optional[SecretStr]) -> Optional[SecretStr]:
        return value if value and value.get_secret_value().strip() else None
