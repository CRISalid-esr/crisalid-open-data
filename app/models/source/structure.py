"""
What is read from the knowledge graph about a structure, public or not.

Field names are those of the GraphQL API. Nothing here may be published as is: see
`app.models.public` for what may.
"""
from datetime import date
from typing import Optional, Tuple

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


class StructureIdentity(SourceModel):
    """What designates a structure, and all that is read about the target of a link."""
    uid: str
    public_id: Optional[str] = None
    external: bool = False

    @field_validator("external", mode="before")
    @classmethod
    def _missing_means_internal(cls, value):
        """Internal is the cautious reading: internal structures go through the rules."""
        return False if value is None else value


class SourceInclusion(SourceModel):
    """A PART_OF link."""
    target: StructureIdentity
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class SourceMembership(SourceModel):
    """A MEMBER_OF link; the position is the type of supervision."""
    target: StructureIdentity
    position: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class StructureSource(StructureIdentity):
    """A structure, as read from the knowledge graph."""
    types: Tuple[str, ...] = ()
    national_type: Optional[str] = None
    long_labels: Tuple[SourceLiteral, ...] = ()
    short_labels: Tuple[SourceLiteral, ...] = ()
    descriptions: Tuple[SourceLiteral, ...] = ()
    identifiers: Tuple[SourceIdentifier, ...] = ()
    part_of: Tuple[SourceInclusion, ...] = ()
    member_of: Tuple[SourceMembership, ...] = ()
