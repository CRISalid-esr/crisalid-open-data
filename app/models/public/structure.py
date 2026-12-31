"""
What may be published about a structure.

These models hold the privacy guarantees: they have no `uid` field, refuse any extra
field, and accept no `local` identifier.
"""
from datetime import date
from enum import Enum
from typing import Optional, Tuple
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PublicModel(BaseModel):
    """Base of the public models: read-only, and closed to any undeclared field."""
    model_config = ConfigDict(frozen=True, extra="forbid")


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


class StructureScope(str, Enum):
    """Whose structure it is, which fixes the identifier used in its IRI."""
    INTERNAL = "structure"
    EXTERNAL = "external-structure"


class StructureRef(PublicModel):
    """
    Designates a structure by the one identifier that its scope allows in IRIs: the
    `public_id` of an internal structure, the `uid` of an external one.
    """
    scope: StructureScope
    identifier: str = Field(min_length=1)

    @model_validator(mode="after")
    def _check_identifier(self):
        if self.scope is StructureScope.INTERNAL and not _is_public_id(self.identifier):
            # The message must not repeat the value, which may be a local identifier
            raise ValueError("an internal structure is designated by its public_id, a UUID")
        if self.identifier in (".", ".."):
            raise ValueError("the identifier cannot be a path segment of an IRI")
        return self


def _is_public_id(value: str) -> bool:
    """Tell whether a value has the form of a public_id: a UUID in canonical form."""
    try:
        return str(UUID(value)) == value
    except ValueError:
        return False


class PublicLiteral(PublicModel):
    """A text with its language, as given by the source."""
    value: str
    language: Optional[str] = None


class PublicIdentifier(PublicModel):
    """An identifier of a type that may be published."""
    type: PublicIdentifierType
    value: str = Field(min_length=1)


class PublicInclusion(PublicModel):
    """The inclusion of the structure in another."""
    target: StructureRef
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class PublicMembership(PublicModel):
    """The membership of the structure in another, or its supervision by another."""
    target: StructureRef
    position: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class PublicStructure(PublicModel):
    """The public view of a structure, the only input of conversion."""
    ref: StructureRef
    kind: Optional[StructureKind] = None
    national_type: Optional[NationalStructureType] = None
    names: Tuple[PublicLiteral, ...] = ()
    acronyms: Tuple[PublicLiteral, ...] = ()
    descriptions: Tuple[PublicLiteral, ...] = ()
    identifiers: Tuple[PublicIdentifier, ...] = ()
    part_of: Tuple[PublicInclusion, ...] = ()
    member_of: Tuple[PublicMembership, ...] = ()
