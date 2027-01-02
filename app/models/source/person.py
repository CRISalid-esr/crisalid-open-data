"""
What is read from the knowledge graph about a person, public or not.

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
from app.models.source.structure import StructureIdentity


class LabelledStructure(StructureIdentity):
    """
    The structure at the other end of a link. Its labels are required: without them, a
    doctoral school could not be told from another structure.
    """
    types: Tuple[str, ...]


class SourcePersonName(SourceModel):
    """A structured name. Nothing tells a former name from the current one."""
    first_names: Tuple[SourceLiteral, ...] = ()
    last_names: Tuple[SourceLiteral, ...] = ()


class SourcePersonMembership(SourceModel):
    """A MEMBER_OF link."""
    target: LabelledStructure
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class SourceEmployment(SourceModel):
    """An EMPLOYED_AT link."""
    target: LabelledStructure
    position_code: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class SourceResponsibilityPosition(SourceModel):
    """
    The position held through a responsibility. Its local code is not read: what is tested
    and published is the generic one.
    """
    generic_code: str
    labels: Tuple[SourceLiteral, ...] = ()


class SourceResponsibility(SourceModel):
    """A responsibility in a structure. Its own labels take precedence over the position's."""
    target: LabelledStructure
    position: SourceResponsibilityPosition
    labels: Tuple[SourceLiteral, ...] = ()
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class PersonIdentity(EntityIdentity):
    """What designates a person."""


class PersonSource(PersonIdentity):
    """A person, as read from the knowledge graph."""
    display_name: Optional[str] = None
    names: Tuple[SourcePersonName, ...] = ()
    identifiers: Tuple[SourceIdentifier, ...] = ()
    has_documents: bool  # duplicates awaiting removal do not count
    memberships: Tuple[SourcePersonMembership, ...] = ()
    employments: Tuple[SourceEmployment, ...] = ()
    responsibilities: Tuple[SourceResponsibility, ...] = ()
