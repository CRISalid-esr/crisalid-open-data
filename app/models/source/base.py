"""
What the source models of all entity types share.
"""
from typing import Optional

from pydantic import BaseModel, ConfigDict, field_validator


class SourceModel(BaseModel):
    """Base of the source models: read-only, so that a rule cannot alter its input."""
    model_config = ConfigDict(frozen=True, extra="ignore")


class SourceLiteral(SourceModel):
    """A text with a language, which is not guaranteed to be a valid language tag."""
    value: str
    language: Optional[str] = None


class SourceIdentifier(SourceModel):
    """An identifier of any type, local ones included."""
    type: str
    value: str


class EntityIdentity(SourceModel):
    """What designates an entity."""
    uid: str
    public_id: Optional[str] = None
    external: bool = False

    @field_validator("external", mode="before")
    @classmethod
    def _missing_means_internal(cls, value):
        """Internal is the cautious reading: internal entities go through the rules."""
        return False if value is None else value
