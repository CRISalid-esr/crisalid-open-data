"""
Default rule and public views of structures.
"""
from typing import Dict, Iterable, Optional, Tuple

from app.models.public.base import PublicLiteral
from app.models.public.structure import (
    NationalStructureType,
    PublicIdentifier,
    PublicIdentifierType,
    PublicInclusion,
    PublicMembership,
    PublicStructure,
    StructureKind,
)
from app.models.source.base import SourceLiteral
from app.models.source.person import LabelledStructure
from app.models.source.structure import StructureSource
from app.rules.context import EvaluationContext
from app.rules.entity_types import EXTERNAL_STRUCTURE, STRUCTURE
from app.rules.refs import structure_ref
from app.rules.registry import RuleRegistry

# The general labels (OrganizationUnit, Unit) are left out on purpose: a unit of a new
# kind stays unpublished until its label is added here.
KINDS_BY_LABEL = {
    "Institution": StructureKind.INSTITUTION,
    "InstitutionSubdivision": StructureKind.INSTITUTION_SUBDIVISION,
    "DoctoralSchool": StructureKind.DOCTORAL_SCHOOL,
    "ResearchUnit": StructureKind.RESEARCH_UNIT,
    "SupportUnit": StructureKind.SUPPORT_UNIT,
    "AdministrativeUnit": StructureKind.ADMINISTRATIVE_UNIT,
    "TeachingUnit": StructureKind.TEACHING_UNIT,
    "UnitSubdivision": StructureKind.UNIT_SUBDIVISION,
    "Team": StructureKind.TEAM,
}

# `nns` is the name that the knowledge graph gives to RNSR numbers
_IDENTIFIER_TYPES = {item.value: item for item in PublicIdentifierType} | {
    "nns": PublicIdentifierType.RNSR
}
_NATIONAL_TYPES = {item.value: item for item in NationalStructureType}


def structure_kind(structure: StructureSource | LabelledStructure) -> Optional[StructureKind]:
    """
    Find the kind of a structure from its labels

    :param structure: the structure, or the target of a link if its labels are known
    :return: its kind, or None if it has no known kind, or several
    """
    kinds = {KINDS_BY_LABEL[label] for label in structure.types if label in KINDS_BY_LABEL}
    return kinds.pop() if len(kinds) == 1 else None


def is_of_known_kind(structure: StructureSource, _context: EvaluationContext) -> bool:
    """STRUCT-01: the structure is of a known kind."""
    return structure_kind(structure) is not None


def structure_view(structure: StructureSource) -> PublicStructure:
    """
    Default public view of a structure, internal or external. What is not known to be
    public is left out: local and unknown identifiers, unknown national types.

    :param structure: the structure
    :return: its public view
    """
    return PublicStructure(
        ref=structure_ref(structure),
        kind=structure_kind(structure),
        national_type=_NATIONAL_TYPES.get(structure.national_type),
        names=public_literals(structure.long_labels),
        acronyms=public_literals(structure.short_labels),
        descriptions=public_literals(structure.descriptions),
        identifiers=tuple(
            PublicIdentifier(type=_IDENTIFIER_TYPES[item.type], value=item.value)
            for item in structure.identifiers
            if item.type in _IDENTIFIER_TYPES and item.value
        ),
        part_of=tuple(
            PublicInclusion(target=target, start_date=link.start_date, end_date=link.end_date)
            for link in structure.part_of
            if (target := structure_ref(link.target))
        ),
        member_of=tuple(
            PublicMembership(
                target=target,
                position=link.position,
                start_date=link.start_date,
                end_date=link.end_date,
            )
            for link in structure.member_of
            if (target := structure_ref(link.target))
        ),
    )


def public_literals(literals: Iterable[SourceLiteral]) -> Tuple[PublicLiteral, ...]:
    """Copy texts to a public view."""
    return tuple(PublicLiteral(value=item.value, language=item.language) for item in literals)


def register(registry: RuleRegistry, wordings: Dict[str, str]) -> None:
    """
    Register the defaults of structures

    :param registry: the registry to fill
    :param wordings: French wordings by identifier
    """
    registry.condition(STRUCTURE, "STRUCT-01", wordings.get("STRUCT-01"))(is_of_known_kind)
    registry.view(STRUCTURE)(structure_view)
    registry.view(EXTERNAL_STRUCTURE)(structure_view)
