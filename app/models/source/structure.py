"""
What is read from the knowledge graph about a structure, public or not.

Field names are those of the GraphQL API. Nothing here may be published as is: see
`app.models.public` for what may.
"""
from datetime import date
from typing import Optional, Tuple

from app.models.source.base import (
    EntityIdentity,
    SourceIdentifier,
    SourceLiteral,
    SourceModel,
)


class StructureIdentity(EntityIdentity):
    """What designates a structure, and all that is read about the target of a link."""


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
