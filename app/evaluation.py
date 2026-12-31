"""
Everything a decision depends on, loaded before the rules are applied: they perform no I/O.
"""
from datetime import date
from typing import Dict, Mapping, Optional, Set

from app.models.source.structure import StructureSource
from app.rules.context import EvaluationContext
from app.rules.engine import Decision, Publication, RuleEngine
from app.rules.registry import EXTERNAL_STRUCTURE, STRUCTURE
from app.source.base import StructuresSource


class EvaluationError(Exception):
    """A question about publication that has no answer. The condition that asks it fails."""


async def load(source: StructuresSource, uid: str) -> Dict[str, Optional[StructureSource]]:
    """
    Read a structure, the targets of its links, their own targets, and so on

    :param source: the source
    :param uid: `uid` of the structure to start from
    :return: the structures by `uid`, with None for those that do not exist
    """
    loaded: Dict[str, Optional[StructureSource]] = {}
    pending = {uid}
    while pending:
        found = await source.read(sorted(pending))
        loaded.update((item, found.get(item)) for item in pending)
        pending = {
            link.target.uid
            for structure in found.values()
            for link in (*structure.part_of, *structure.member_of)
        } - loaded.keys()
    return loaded


class LoadedStructures:
    """Applies the rules to loaded structures, each decided once."""

    def __init__(
            self, engine: RuleEngine, structures: Mapping[str, Optional[StructureSource]],
            today: date,
    ):
        self._engine = engine
        self._structures = structures
        self._context = EvaluationContext(today=today, is_published=self.is_published)
        self._decisions: Dict[str, Decision] = {}
        self._in_progress: Set[str] = set()

    def publish(self, uid: str) -> Publication:
        """
        Decide whether a structure is published and prepare what will be converted

        :param uid: `uid` of a loaded structure that exists
        :return: the decision, with the public view if the structure is published
        """
        structure = self._structures[uid]
        if structure is None:
            raise EvaluationError("The structure does not exist")
        # Decided first like any other, so that loops of conditions are seen from here too
        decision = self._decide(structure)
        if not decision.published:
            return Publication(decision)
        return self._engine.publish(structure, self._context)

    def is_published(self, entity_type: str, uid: str) -> bool:
        """
        Tell whether a structure is published, for the conditions and the links

        :param entity_type: `structure` or `external-structure`
        :param uid: `uid` of a loaded structure
        :return: False if the structure does not exist, or is not of this type
        """
        if entity_type not in (STRUCTURE, EXTERNAL_STRUCTURE):
            raise EvaluationError("Publication of an unknown entity type")
        if uid not in self._structures:
            raise EvaluationError("Publication of a structure that was not loaded")
        structure = self._structures[uid]
        if structure is None or structure.external != (entity_type == EXTERNAL_STRUCTURE):
            return False
        return self._decide(structure).published

    def _decide(self, structure: StructureSource) -> Decision:
        uid = structure.uid
        if uid in self._in_progress:
            raise EvaluationError("Conditions depend on each other in a loop")
        if uid not in self._decisions:
            self._in_progress.add(uid)
            try:
                self._decisions[uid] = self._engine.evaluate(structure, self._context)
            finally:
                self._in_progress.remove(uid)
        return self._decisions[uid]
