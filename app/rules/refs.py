"""
References to entities, built here and nowhere else.
"""
from typing import Optional

from pydantic import ValidationError

from app.models.public.base import EntityKind, EntityRef
from app.models.source.person import PersonIdentity
from app.models.source.structure import StructureIdentity


def structure_ref(structure: StructureIdentity) -> Optional[EntityRef]:
    """
    Build the public reference to a structure. The `uid` of an internal structure embeds
    a local identifier: it is never used in place of a missing `public_id`.

    :param structure: the structure, or the target of a link
    :return: the reference, or None without a valid identifier for its kind
    """
    if structure.external:
        return _ref(EntityKind.EXTERNAL_STRUCTURE, structure.uid)
    return _ref(EntityKind.STRUCTURE, structure.public_id)


def person_ref(person: PersonIdentity) -> Optional[EntityRef]:
    """
    Build the public reference to an internal person. An external one never has any.

    :param person: the person
    :return: the reference, or None without a valid `public_id`
    """
    return None if person.external else _ref(EntityKind.PERSON, person.public_id)


def _ref(kind: EntityKind, identifier: Optional[str]) -> Optional[EntityRef]:
    try:
        return EntityRef(kind=kind, identifier=identifier)
    except ValidationError:
        return None
