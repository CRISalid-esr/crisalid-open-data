"""
Sync of one entity: the single path by which data enters or leaves the triple store.
"""
from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Callable, Dict, List, Mapping, Optional, Tuple

from loguru import logger
from pydantic import ValidationError
from rdflib import Graph, URIRef

from app.evaluation import LoadedEntities, load
from app.mapping.iris import InvalidIriError, PublicIris
from app.mapping.structures import to_triples
from app.models.keys import EntityKey
from app.models.public.base import EntityKind, EntityRef
from app.rules.engine import Decision, RuleEngine
from app.rules.entity_types import ENTITY_TYPES
from app.source.base import StructuresSource
from app.store.base import RdfStore


class InvalidPublicIdError(ValueError):
    """A public identifier of an unexpected form. The message does not repeat it."""


class Change(str, Enum):
    """What a sync changed in the publication of an entity."""
    ENTERED = "entered"
    LEFT = "left"
    UNCHANGED = "unchanged"
    MISSING = "missing"  # no such internal entity in the source


@dataclass(frozen=True)
class Outcome:
    """
    Result of a sync. `iri` is the address of the entity, if it has one, and `written`
    gives the graphs written, in order.
    """
    entity_type: str
    uid: str
    change: Change
    decision: Optional[Decision] = None
    iri: Optional[str] = None
    written: Tuple[str, ...] = ()


@dataclass(frozen=True)
class Pipeline:
    """Reads, decides, converts, then writes or removes. `sources` are given by entity type."""
    sources: Mapping[str, StructuresSource]
    store: RdfStore
    engine: RuleEngine
    iris: PublicIris
    today: Callable[[], date] = date.today

    async def sync(self, entity_type: str, uid: str) -> Outcome:
        """
        Bring the graph of an internal entity in line with the source

        :param entity_type: type of the entity
        :param uid: its `uid`
        :return: what was decided and done
        :raises SourceError: if the source cannot be read; the store is then not modified
        :raises StoreError: if the store refuses an operation
        """
        loaded = LoadedEntities(
            self.engine, await load(self.sources, entity_type, uid), self.today()
        )
        entity = loaded.get(entity_type, uid)
        if entity is None:
            # Without the entity, its address is unknown: see `remove`.
            # Shared objects are only written by the entities that refer to them.
            return Outcome(entity_type, uid, Change.MISSING)
        publication = loaded.publish(entity_type, uid)
        ref = ENTITY_TYPES[entity_type].ref(entity)
        iri = self.iris.build(ref) if ref else None
        # Everything is converted before the first write
        graphs = self._convert(EntityKey(entity_type, uid), loaded) if publication.view else {}
        had_graph = iri is not None and await self.store.has_graph(iri)
        for graph_iri, graph in graphs.items():
            await self.store.replace_graph(graph_iri, graph)
        if had_graph and not graphs:
            await self.store.delete_graph(iri)
        change = Change.UNCHANGED
        if had_graph != bool(graphs):
            change = Change.ENTERED if graphs else Change.LEFT
        outcome = Outcome(
            entity_type, uid, change, publication.decision, iri, tuple(graphs)
        )
        _log(outcome)
        return outcome

    async def remove(self, entity_type: str, uid: str, public_id: str) -> Outcome:
        """
        Delete the graph of an internal entity that is not in the source any more

        :param entity_type: type of the entity
        :param uid: its `uid`, for the logs only
        :param public_id: its public identifier, which gives the address of its graph
        :return: what was done; the change is `missing` if there was no graph
        :raises InvalidPublicIdError: if the identifier is not a UUID
        :raises StoreError: if the store refuses an operation
        """
        try:
            ref = EntityRef(kind=EntityKind(entity_type), identifier=public_id)
        except ValidationError:
            raise InvalidPublicIdError("The public_id is not a valid UUID") from None
        iri = self.iris.build(ref)
        change = Change.MISSING
        if await self.store.has_graph(iri):
            await self.store.delete_graph(iri)
            change = Change.LEFT
        outcome = Outcome(entity_type, uid, change, iri=iri)
        _log(outcome)
        return outcome

    def _convert(self, key: EntityKey, loaded: LoadedEntities) -> Dict[str, Graph]:
        """
        Convert a published entity and the shared objects that its triples refer to,
        directly or through one another

        :return: the graphs by IRI, in the order to write them: that of the entity last,
            so that no link leads to a missing graph
        """
        graphs: Dict[str, Graph] = {}
        pending: List[EntityKey] = [key]
        while pending:
            graph = to_triples(loaded.publish(*pending.pop()).view, self.iris)
            graphs[str(graph.identifier)] = graph
            pending += [
                target for iri, target in self._shared_targets(graph).items()
                if iri not in graphs and target not in pending
            ]
        return dict(reversed(graphs.items()))

    def _shared_targets(self, graph: Graph) -> Dict[str, EntityKey]:
        """
        Find the shared objects that a graph refers to. The public view is not enough:
        some of its links give no triple.

        :return: the objects by IRI
        """
        targets = {}
        for node in sorted(set(graph.objects())):
            if not isinstance(node, URIRef):
                continue
            try:
                ref = self.iris.parse(str(node))
            except InvalidIriError:
                continue
            if ENTITY_TYPES[ref.kind.value].shared:
                # The identifier of a shared object is its `uid`
                targets[str(node)] = EntityKey(ref.kind.value, ref.identifier)
        return targets


def _log(outcome: Outcome) -> None:
    decision = outcome.decision
    fields = {
        "entity_type": outcome.entity_type, "uid": outcome.uid, "change": outcome.change.value
    }
    if decision and decision.failed_condition:
        fields["condition"] = decision.failed_condition
    if decision and decision.error:
        fields["error"] = decision.error
    level = "INFO" if outcome.change in (Change.ENTERED, Change.LEFT) else "DEBUG"
    logger.bind(**fields).log(level, "Publication {}", outcome.change.value)
