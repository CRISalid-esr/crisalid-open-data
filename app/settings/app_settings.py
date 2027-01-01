import re
from typing import Any, Optional, Tuple

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.mapping.iris import normalize_base_iri

_HTTP_URL = re.compile(r"https?://[^\s/]+\S*")
_AMQP_PORT = 5672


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
    # Optional here, since only `listen` needs them: see `missing_broker_settings`
    amqp_host: Optional[str] = Field(default=None, validation_alias="AMQP_HOST")
    amqp_port: int = Field(default=_AMQP_PORT, ge=1, le=65535, validation_alias="AMQP_PORT")
    amqp_user: Optional[str] = Field(default=None, validation_alias="AMQP_USER")
    amqp_password: Optional[SecretStr] = Field(default=None, validation_alias="AMQP_PASSWORD")
    # Used by `listen` only, which opens no port without it
    health_port: Optional[int] = Field(
        default=None, ge=1, le=65535, validation_alias="HEALTH_PORT"
    )

    @property
    def missing_broker_settings(self) -> Tuple[str, ...]:
        """Names of the variables that `listen` requires and that are not set."""
        required = {
            "AMQP_HOST": self.amqp_host,
            "AMQP_USER": self.amqp_user,
            "AMQP_PASSWORD": self.amqp_password,
        }
        return tuple(name for name, value in required.items() if value is None)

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

    @field_validator("rules_module", "amqp_host", "amqp_user")
    @classmethod
    def _blank_text_is_none(cls, value: Optional[str]) -> Optional[str]:
        """Container configurations pass an empty variable for "not configured"."""
        return (value or "").strip() or None

    @field_validator("amqp_port", mode="before")
    @classmethod
    def _blank_port_is_default(cls, value: Any) -> Any:
        return _AMQP_PORT if isinstance(value, str) and not value.strip() else value

    @field_validator("health_port", mode="before")
    @classmethod
    def _blank_port_is_none(cls, value: Any) -> Any:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("graphql_api_key", "amqp_password")
    @classmethod
    def _blank_secret_is_none(cls, value: Optional[SecretStr]) -> Optional[SecretStr]:
        return value if value and value.get_secret_value().strip() else None
