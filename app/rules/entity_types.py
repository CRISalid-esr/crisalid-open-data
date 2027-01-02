"""
Declaration of the entity types. The engine, the evaluation and the registry know nothing
else about them.
"""
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Mapping, Optional, Tuple, Type

from app.models.public.base import EntityKind, EntityRef, PublicModel
from app.models.public.person import PublicPerson
from app.models.public.structure import PublicStructure
from app.models.source.base import EntityIdentity
from app.models.source.person import PersonIdentity
from app.models.source.structure import StructureIdentity
from app.rules.refs import person_ref, structure_ref

STRUCTURE = EntityKind.STRUCTURE.value
EXTERNAL_STRUCTURE = EntityKind.EXTERNAL_STRUCTURE.value
PERSON = EntityKind.PERSON.value


@dataclass(frozen=True)
class EntityType:  # pylint: disable=too-many-instance-attributes
    """
    A type of entity. Its name is also the kind of its references.

    - `source_model`, `external`: what its entities are recognised by, as well as the
      targets of links, which are instances of a parent of the full model;
    - `source`: name of the type whose source reads it, its own by default;
    - `rank`: conditions may only ask about types of the same rank or a lower one;
    - `shared`: it has a public view but no condition, since its entities are published
      because a published entity refers to them;
    - `links`: for each link field of the public view, the source fields that may feed it.
    """
    name: str
    source_model: Type[EntityIdentity]
    public_model: Type[PublicModel]
    ref: Callable[[Any], Optional[EntityRef]]
    rank: int
    links: Mapping[str, Tuple[str, ...]] = field(default_factory=dict)
    external: bool = False
    shared: bool = False
    source: str = ""

    def __post_init__(self) -> None:
        if not self.source:
            object.__setattr__(self, "source", self.name)


# Both kinds of link between structures may be presented as the other by a public view
_STRUCTURE_LINKS = {
    "part_of": ("part_of", "member_of"),
    "member_of": ("part_of", "member_of"),
}

ENTITY_TYPES: Dict[str, EntityType] = {
    item.name: item for item in (
        EntityType(
            STRUCTURE, StructureIdentity, PublicStructure, structure_ref,
            rank=0, links=_STRUCTURE_LINKS,
        ),
        EntityType(
            EXTERNAL_STRUCTURE, StructureIdentity, PublicStructure, structure_ref,
            rank=0, links=_STRUCTURE_LINKS, external=True, shared=True, source=STRUCTURE,
        ),
        # External people have no type: they are never entities
        EntityType(
            PERSON, PersonIdentity, PublicPerson, person_ref, rank=1,
            # None of these links may be presented as another
            links={
                "memberships": ("memberships",),
                "employments": ("employments",),
                "responsibilities": ("responsibilities",),
            },
        ),
    )
}


def type_of(entity: EntityIdentity) -> Optional[EntityType]:
    """
    Find the type of an entity

    :param entity: the entity, or the target of a link
    :return: its type, or None if it can never be an entity of the store
    """
    return next((
        item for item in ENTITY_TYPES.values()
        if isinstance(entity, item.source_model) and entity.external == item.external
    ), None)


def targets(entity: EntityIdentity, public_field: Optional[str] = None) -> Tuple[Any, ...]:
    """
    List the targets of the links of an entity

    :param entity: the entity, as read from the source
    :param public_field: keep the links that may feed this field of the public view only
    :return: the targets, possibly repeated
    """
    entity_type = type_of(entity)
    if entity_type is None:
        return ()
    links = entity_type.links
    names = links[public_field] if public_field else dict.fromkeys(
        name for names in links.values() for name in names
    )
    return tuple(link.target for name in names for link in getattr(entity, name))
