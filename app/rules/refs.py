"""
References to structures, built here and nowhere else.
"""
from typing import Optional

from pydantic import ValidationError

from app.models.public.structure import StructureRef, StructureScope
from app.models.source.structure import StructureIdentity


def structure_ref(structure: StructureIdentity) -> Optional[StructureRef]:
    """
    Build the public reference to a structure. The `uid` of an internal structure embeds
    a local identifier: it is never used in place of a missing `public_id`.

    :param structure: the structure, or the target of a link
    :return: the reference, or None without a valid identifier for its scope
    """
    if structure.external:
        scope, identifier = StructureScope.EXTERNAL, structure.uid
    else:
        scope, identifier = StructureScope.INTERNAL, structure.public_id
    try:
        return StructureRef(scope=scope, identifier=identifier)
    except ValidationError:
        return None
