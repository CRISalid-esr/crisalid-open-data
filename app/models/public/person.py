"""
What may be published about an internal person.

These models hold the privacy guarantees: they have no `uid` field, refuse any extra
field, and accept neither `eppn`, `local` nor `oscar` identifiers.
"""
from datetime import date
from enum import Enum
from typing import Annotated, Optional, Tuple

from pydantic import AfterValidator, Field, model_validator

from app.models.public.base import (
    EntityKind,
    EntityRef,
    PublicLiteral,
    PublicModel,
    RefToStructure,
)


class PublicPersonIdentifierType(str, Enum):
    """The identifier types that may be published about a person."""
    ORCID = "orcid"
    IDREF = "idref"
    IDHALS = "idhals"
    IDHALI = "idhali"
    SCOPUS = "scopus"


class PositionCode(str, Enum):
    """The codes of positions known to the service, copied from crisalid-ikg."""
    PR = "PR"
    DIR = "DIR"
    PHYS = "Phys"
    ASTRO = "Astro"
    PUPH = "PUPH"
    PR_AUTMIN = "PR_AutMin"
    ATER = "ATER"
    MCF = "MCF"
    PHYS_ADJ = "Phys_adj"
    ASTRO_ADJ = "Astro_adj"
    MCUPH = "MCUPH"
    MC_AUTMIN = "MC_AutMin"
    PREM = "PREM"
    MCFEM = "MCFEM"
    CCA = "CCA"
    AHU = "AHU"
    PHU = "PHU"
    ECC = "ECC"
    PAST = "PAST"
    AUTRE_EC = "Autre_EC"
    CHPJ = "ChPJ"
    DR = "DR"
    CR = "CR"
    CBIB = "CBIB"
    CPAT = "CPAT"
    DREM = "DREM"
    CJC = "CJC"
    C_CONTRACTUEL = "C_contractuel"
    POST_DOC = "Post-doc"
    INVITE = "Invité"
    DOCTEUR = "Docteur"
    AUTRE_CH = "Autre_Ch"
    PRAG = "PRAG"
    PCAP = "PCAP"
    IR = "IR"
    IE = "IE"
    AI = "AI"
    TECH = "TECH"
    AJT = "AJT"
    BIB = "BIB"
    BIBAS = "BIBAS"
    ASBIB = "ASBIB"
    MABIB = "MABIB"
    PH = "PH"
    AJH = "AJH"
    ASPM = "ASPM"
    SEC = "SEC"
    TEC = "TEC"
    INF = "INF"
    SF = "SF"
    ARC = "ARC"
    CS = "CS"
    IGH = "Igh"
    CP = "CP"
    PATP = "PATP"
    CDD = "CDD"
    CDDA = "CDDA"
    CDDB = "CDDB"
    CDDC = "CDDC"
    AUTRE_AP = "Autre_AP"
    STAG = "Stag"


class ResponsibilityCode(str, Enum):
    """
    The generic codes of organizational responsibilities, copied from crisalid-ikg. Those
    that only control access, such as `TECH_ADMIN`, must never be added.
    """
    P00 = "P00"
    P10 = "P10"
    P50 = "P50"
    P51 = "P51"
    P70 = "P70"
    P71 = "P71"
    D30 = "D30"
    D35 = "D35"
    J60 = "J60"
    F10 = "F10"
    J61 = "J61"
    R00 = "R00"
    R40 = "R40"
    H40 = "H40"


def _check_person(ref: EntityRef) -> EntityRef:
    if ref.kind is not EntityKind.PERSON:
        raise ValueError("a person is expected")
    return ref


class PublicPersonIdentifier(PublicModel):
    """An identifier of a type that may be published."""
    type: PublicPersonIdentifierType
    value: str = Field(min_length=1)


class PublicPersonName(PublicModel):
    """The current name of a person. There is no room for its variants."""
    display_name: Optional[PublicLiteral] = None
    first_names: Tuple[PublicLiteral, ...] = ()
    family_names: Tuple[PublicLiteral, ...] = ()

    @model_validator(mode="after")
    def _check_not_blank(self):
        texts = (*self.first_names, *self.family_names)
        if self.display_name:
            texts += (self.display_name,)
        if not any(text.value.strip() for text in texts):
            raise ValueError("a name needs at least one text that is not blank")
        return self


class PublicPersonMembership(PublicModel):
    """The membership of the person in a structure."""
    target: RefToStructure
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class PublicEmployment(PublicModel):
    """The employment of the person by a structure."""
    target: RefToStructure
    position: Optional[PositionCode] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class PublicResponsibility(PublicModel):
    """An organizational responsibility of the person in a structure."""
    target: RefToStructure
    code: ResponsibilityCode
    titles: Tuple[PublicLiteral, ...] = ()
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class PublicPerson(PublicModel):
    """The public view of a person, the only input of conversion."""
    ref: Annotated[EntityRef, AfterValidator(_check_person)]
    name: PublicPersonName
    identifiers: Tuple[PublicPersonIdentifier, ...] = ()
    memberships: Tuple[PublicPersonMembership, ...] = ()
    employments: Tuple[PublicEmployment, ...] = ()
    responsibilities: Tuple[PublicResponsibility, ...] = ()
