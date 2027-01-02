"""
What the public models of all entity types share.
"""
from enum import Enum
from typing import Annotated, Optional
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


class PublicModel(BaseModel):
    """Base of the public models: read-only, and closed to any undeclared field."""
    model_config = ConfigDict(frozen=True, extra="forbid")


class EntityKind(str, Enum):
    """What an address designates, which fixes the identifier used in it."""
    STRUCTURE = "structure"
    EXTERNAL_STRUCTURE = "external-structure"
    PERSON = "person"


# Compared by value, so that a plain string is found too
STRUCTURE_KINDS = (EntityKind.STRUCTURE, EntityKind.EXTERNAL_STRUCTURE)

# The institution's own agents, designated by their `public_id`
INTERNAL_KINDS = frozenset({EntityKind.STRUCTURE, EntityKind.PERSON})


class EntityRef(PublicModel):
    """
    Designates an entity by the one identifier that its kind allows in IRIs: the
    `public_id` of an internal one, the `uid` of an external structure.
    """
    kind: EntityKind
    identifier: str = Field(min_length=1)

    @model_validator(mode="after")
    def _check_identifier(self):
        if self.kind in INTERNAL_KINDS and not _is_public_id(self.identifier):
            # The message must not repeat the value, which may be a local identifier
            raise ValueError("an internal entity is designated by its public_id, a UUID")
        if self.identifier in (".", ".."):
            raise ValueError("the identifier cannot be a path segment of an IRI")
        return self


def _is_public_id(value: str) -> bool:
    """Tell whether a value has the form of a public_id: a UUID in canonical form."""
    try:
        return str(UUID(value)) == value
    except ValueError:
        return False


def _check_structure(ref: EntityRef) -> EntityRef:
    if ref.kind not in STRUCTURE_KINDS:
        raise ValueError("a structure is expected")
    return ref


# A reference that only accepts a structure, internal or external
RefToStructure = Annotated[EntityRef, AfterValidator(_check_structure)]


class PublicLiteral(PublicModel):
    """A text with its language, as given by the source."""
    value: str
    language: Optional[str] = None
