from typing import Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.mapping.iris import normalize_base_iri


class AppSettings(BaseSettings):
    """
    Settings shared by all environments.

    Each setting is read from the environment variable given by its alias, so that
    validation errors name the variable to fix.
    """
    model_config = SettingsConfigDict(extra="ignore")

    public_base_iri: str = Field(validation_alias="PUBLIC_BASE_IRI")
    rules_module: Optional[str] = Field(default=None, validation_alias="RULES_MODULE")
    rules_use_defaults: bool = Field(default=True, validation_alias="RULES_USE_DEFAULTS")

    @field_validator("public_base_iri")
    @classmethod
    def _normalize_public_base_iri(cls, value: str) -> str:
        return normalize_base_iri(value)

    @field_validator("rules_module")
    @classmethod
    def _blank_module_is_none(cls, value: Optional[str]) -> Optional[str]:
        """Container configurations pass an empty variable for "not configured"."""
        return (value or "").strip() or None
