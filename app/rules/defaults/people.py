"""
Default rule and public view of people.
"""
from typing import Dict, Optional, Tuple

from app.models.public.base import PublicLiteral
from app.models.public.person import (
    PositionCode,
    PublicEmployment,
    PublicPerson,
    PublicPersonIdentifier,
    PublicPersonIdentifierType,
    PublicPersonMembership,
    PublicPersonName,
    PublicResponsibility,
    ResponsibilityCode,
)
from app.models.public.structure import StructureKind
from app.models.source.person import PersonSource, SourceResponsibility
from app.rules.context import EvaluationContext
from app.rules.defaults.structures import KINDS_BY_LABEL, public_literals, structure_kind
from app.rules.entity_types import PERSON, STRUCTURE
from app.rules.refs import person_ref, structure_ref
from app.rules.registry import RuleRegistry

# Codes that describe a type of contract or an internship, not a position
CONTRACT_CODES = frozenset({
    PositionCode.CDD, PositionCode.CDDA, PositionCode.CDDB, PositionCode.CDDC, PositionCode.STAG,
})

_IDENTIFIER_TYPES = {item.value: item for item in PublicPersonIdentifierType}
_POSITIONS = {item.value: item for item in PositionCode if item not in CONTRACT_CODES}
_RESPONSIBILITIES = {item.value: item for item in ResponsibilityCode}


def has_documents_or_research_unit(person: PersonSource, context: EvaluationContext) -> bool:
    """
    PERS-01: the person has a document, or belongs to a published research unit and to no
    doctoral school. Dates are ignored.
    """
    if person.has_documents:
        return True
    structures = [membership.target for membership in person.memberships]
    # One label is enough, even next to that of another kind: an exclusion is read widely
    if any(
            KINDS_BY_LABEL.get(label) is StructureKind.DOCTORAL_SCHOOL
            for structure in structures for label in structure.types
    ):
        return False
    return any(
        structure_kind(structure) is StructureKind.RESEARCH_UNIT
        and context.is_published(STRUCTURE, structure.uid)
        for structure in structures
    )


def person_view(person: PersonSource) -> PublicPerson:
    """
    Default public view of an internal person. What is not known to be public is left out:
    internal and unknown identifiers, unknown positions and types of contract, and
    responsibilities that are not organizational.

    :param person: the person
    :return: their public view
    """
    return PublicPerson(
        ref=person_ref(person),
        name=_name(person),
        identifiers=tuple(
            PublicPersonIdentifier(type=_IDENTIFIER_TYPES[item.type], value=item.value)
            for item in person.identifiers
            if item.type in _IDENTIFIER_TYPES and item.value
        ),
        memberships=tuple(
            PublicPersonMembership(
                target=target, start_date=link.start_date, end_date=link.end_date
            )
            for link in person.memberships
            if (target := structure_ref(link.target))
        ),
        employments=tuple(
            PublicEmployment(
                target=target,
                position=_position(link.position_code),
                start_date=link.start_date,
                end_date=link.end_date,
            )
            for link in person.employments
            if (target := structure_ref(link.target))
        ),
        responsibilities=tuple(
            PublicResponsibility(
                target=target,
                code=code,
                titles=_titles(link),
                start_date=link.start_date,
                end_date=link.end_date,
            )
            for link in person.responsibilities
            if (code := _RESPONSIBILITIES.get(link.position.generic_code))
            and (target := structure_ref(link.target))
        ),
    )


def _name(person: PersonSource) -> PublicPersonName:
    """With several structured names, nothing tells which one is current: none is kept."""
    name = person.names[0] if len(person.names) == 1 else None
    return PublicPersonName(
        display_name=PublicLiteral(value=person.display_name) if person.display_name else None,
        first_names=public_literals(name.first_names) if name else (),
        family_names=public_literals(name.last_names) if name else (),
    )


def _position(code: Optional[str]) -> Optional[PositionCode]:
    return _POSITIONS.get(code)


def _titles(responsibility: SourceResponsibility) -> Tuple[PublicLiteral, ...]:
    """
    Choose one set of labels as a whole: a label of the responsibility in one language must
    not stand next to one of the position in another, which it may contradict.
    """
    own, default = (
        tuple(label for label in public_literals(labels) if label.value.strip())
        for labels in (responsibility.labels, responsibility.position.labels)
    )
    return own or default


def register(registry: RuleRegistry, wordings: Dict[str, str]) -> None:
    """
    Register the defaults of people

    :param registry: the registry to fill
    :param wordings: French wordings by identifier
    """
    registry.condition(PERSON, "PERS-01", wordings.get("PERS-01"))(
        has_documents_or_research_unit
    )
    registry.view(PERSON)(person_view)
