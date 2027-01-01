"""
What may be published about a structure.

These models hold the privacy guarantees: they have no `uid` field, refuse any extra
field, and accept no `local` identifier.
"""
from datetime import date
from enum import Enum
from typing import Optional, Tuple

from pydantic import Field

from app.models.public.base import PublicLiteral, PublicModel, RefToStructure


class PublicIdentifierType(str, Enum):
    """The identifier types that may be published."""
    ROR = "ror"
    ISNI = "isni"
    WIKIDATA = "wikidata"
    RNSR = "rnsr"
    UAI = "uai"
    IDREF = "idref"
    SIREN = "siren"
    SIRET = "siret"
    SCOPUS = "scopus"


class StructureKind(str, Enum):
    """The kinds of structure known to the service."""
    INSTITUTION = "institution"
    INSTITUTION_SUBDIVISION = "institution_subdivision"
    DOCTORAL_SCHOOL = "doctoral_school"
    RESEARCH_UNIT = "research_unit"
    SUPPORT_UNIT = "support_unit"
    ADMINISTRATIVE_UNIT = "administrative_unit"
    TEACHING_UNIT = "teaching_unit"
    UNIT_SUBDIVISION = "unit_subdivision"
    TEAM = "team"


class NationalStructureType(str, Enum):
    """The national types of structure known to the service."""
    UNIV = "UNIV"
    EPE = "EPE"
    EPST = "EPST"
    GE = "GE"
    COMUE = "COMUE"
    UMR = "UMR"
    UAR = "UAR"
    UR = "UR"
    IRL = "IRL"
    UFR = "UFR"
    FAC = "FAC"
    FDR = "FDR"
    ED = "ED"
    GIS = "GIS"
    GIP = "GIP"
    LABEX = "LABEX"
    EUR = "EUR"
    TEAM = "TEAM"
    THEME = "THEME"


class PublicIdentifier(PublicModel):
    """An identifier of a type that may be published."""
    type: PublicIdentifierType
    value: str = Field(min_length=1)


class PublicInclusion(PublicModel):
    """The inclusion of the structure in another."""
    target: RefToStructure
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class PublicMembership(PublicModel):
    """The membership of the structure in another, or its supervision by another."""
    target: RefToStructure
    position: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class PublicStructure(PublicModel):
    """The public view of a structure, the only input of conversion."""
    ref: RefToStructure
    kind: Optional[StructureKind] = None
    national_type: Optional[NationalStructureType] = None
    names: Tuple[PublicLiteral, ...] = ()
    acronyms: Tuple[PublicLiteral, ...] = ()
    descriptions: Tuple[PublicLiteral, ...] = ()
    identifiers: Tuple[PublicIdentifier, ...] = ()
    part_of: Tuple[PublicInclusion, ...] = ()
    member_of: Tuple[PublicMembership, ...] = ()
