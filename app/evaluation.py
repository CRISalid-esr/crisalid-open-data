"""
Everything a decision depends on, loaded before the rules are applied: they perform no I/O.
"""
from datetime import date
from functools import partial
from typing import Any, Dict, Iterable, Mapping, Optional, Protocol, Set

from app.models.keys import EntityKey
from app.models.source.base import EntityIdentity
from app.rules.context import EvaluationContext
from app.rules.engine import Decision, Publication, RuleEngine
from app.rules.entity_types import ENTITY_TYPES, EntityType, targets, type_of

# The entities by the type whose source reads them and by `uid`, None for those that do
# not exist. The source tells whether a structure is external, whatever the links say.
Loaded = Mapping[EntityKey, Optional[EntityIdentity]]


class EvaluationError(Exception):
    """A question about publication that has no answer. The condition that asks it fails."""


class Reader(Protocol):
    """What loading needs from a source."""

    async def read(self, uids: Iterable[str]) -> Mapping[str, Any]:
        """Read entities in full: those that exist, by `uid`."""


async def load(sources: Mapping[str, Reader], entity_type: str, uid: str) -> Loaded:
    """
    Read an entity, the targets of its links, their own targets, and so on

    :param sources: the sources, by entity type
    :param entity_type: type of the entity to start from
    :param uid: its `uid`
    :return: the entities
    """
    loaded: Dict[EntityKey, Optional[EntityIdentity]] = {}
    pending = {_source_key(ENTITY_TYPES[entity_type], uid)}
    while pending:
        entities = []
        for name in sorted({key.entity_type for key in pending}):
            uids = sorted(key.uid for key in pending if key.entity_type == name)
            found = await sources[name].read(uids)
            loaded.update((EntityKey(name, item), found.get(item)) for item in uids)
            entities += found.values()
        pending = {
            _source_key(target_type, target.uid)
            for entity in entities for target in targets(entity)
            if (target_type := type_of(target))
        } - loaded.keys()
    return loaded


def _source_key(entity_type: EntityType, uid: str) -> EntityKey:
    return EntityKey(entity_type.source, uid)


def _is_of_type(entity: EntityIdentity, entity_type: str) -> bool:
    return type_of(entity) is ENTITY_TYPES[entity_type]


class LoadedEntities:
    """Applies the rules to loaded entities, each decided once."""

    def __init__(self, engine: RuleEngine, entities: Loaded, today: date):
        self._engine = engine
        self._entities = entities
        self._today = today
        self._decisions: Dict[EntityKey, Decision] = {}
        self._in_progress: Set[EntityKey] = set()

    def get(self, entity_type: str, uid: str) -> Optional[EntityIdentity]:
        """
        Get a loaded entity

        :param entity_type: its type
        :param uid: its `uid`
        :return: the entity, or None if it does not exist or is not of this type
        """
        entity = self._find(entity_type, uid)
        return entity if entity is not None and _is_of_type(entity, entity_type) else None

    def _find(self, entity_type: str, uid: str) -> Optional[EntityIdentity]:
        """Get what the source of a type gave for a `uid`, external or not."""
        if entity_type not in ENTITY_TYPES:
            raise EvaluationError("Publication of an unknown entity type")
        key = _source_key(ENTITY_TYPES[entity_type], uid)
        if key not in self._entities:
            raise EvaluationError("Publication of an entity that was not loaded")
        return self._entities[key]

    def publish(self, entity_type: str, uid: str) -> Publication:
        """
        Decide whether an entity is published and prepare what will be converted

        :param entity_type: type of the entity
        :param uid: `uid` of a loaded entity that exists
        :return: the decision, with the public view if the entity is published
        """
        entity = self._find(entity_type, uid)
        if entity is None:
            raise EvaluationError("The entity does not exist")
        # Decided first like any other, so that loops of conditions are seen from here too
        decision = self._decide(entity_type, entity)
        if not decision.published:
            return Publication(decision)
        return self._engine.publish(entity, self._context(entity_type))

    def is_published(self, entity_type: str, uid: str) -> bool:
        """
        Tell whether an entity is published, for the conditions and the links

        :param entity_type: type of the entity
        :param uid: `uid` of a loaded entity
        :return: False if the entity does not exist, or is not of this type
        """
        entity = self.get(entity_type, uid)
        return entity is not None and self._decide(entity_type, entity).published

    def _context(self, entity_type: str) -> EvaluationContext:
        """Build what the conditions of a type may know."""
        return EvaluationContext(self._today, partial(self._answer, entity_type))

    def _answer(self, asking_type: str, entity_type: str, uid: str) -> bool:
        asked = ENTITY_TYPES.get(entity_type)
        if asked and asked.rank > ENTITY_TYPES[asking_type].rank:
            raise EvaluationError("Publication of an entity of a later type")
        return self.is_published(entity_type, uid)

    def _decide(self, entity_type: str, entity: EntityIdentity) -> Decision:
        key = EntityKey(entity_type, entity.uid)
        if key in self._in_progress:
            raise EvaluationError("Conditions depend on each other in a loop")
        if key not in self._decisions:
            self._in_progress.add(key)
            try:
                self._decisions[key] = self._engine.evaluate(entity, self._context(entity_type))
            finally:
                self._in_progress.remove(key)
        return self._decisions[key]
