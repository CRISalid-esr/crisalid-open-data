"""
Impact of a change: which entities point to another one, and must be synced again when it
enters or leaves publication.

A shared object has no sync of its own. When one points to the changed entity, the entities
that point to it are looked for in its place.
"""
from dataclasses import dataclass, field
from typing import Dict, Mapping, Set, Tuple

from app.mapping.iris import InvalidIriError, PublicIris
from app.models.keys import EntityKey
from app.models.public.base import EntityRef
from app.rules.entity_types import ENTITY_TYPES, type_of
from app.source.base import EntitySource, SourceError, SourceUnavailableError
from app.store.base import RdfStore


@dataclass(frozen=True)
class Neighbours:
    """
    The entities found. `failures` gives those that could not be identified: the reason, by
    type and IRI.
    """
    entities: Tuple[EntityKey, ...] = ()
    failures: Dict[EntityKey, str] = field(default_factory=dict)


async def neighbours_in_source(
        sources: Mapping[str, EntitySource], entity_type: str, uid: str
) -> Neighbours:
    """
    Find the entities of any type that point to one that exists

    :param sources: the sources, by entity type
    :param entity_type: type of the entity
    :param uid: its `uid`
    :raises SourceError: if the source cannot be read
    """
    found: Dict[EntityKey, None] = {}  # in order
    start = EntityKey(entity_type, uid)
    pending, seen = [start], {start}
    while pending:
        target = pending.pop()
        for source in sources.values():
            for referrer in await source.find_referrers(*target):
                referrer_type = type_of(referrer)
                key = EntityKey(referrer_type.name, referrer.uid)
                if not referrer_type.shared:
                    found[key] = None
                elif key not in seen:
                    seen.add(key)
                    pending.append(key)
    return Neighbours(tuple(found))


async def neighbours_in_store(
        sources: Mapping[str, EntitySource], store: RdfStore, iris: PublicIris, iri: str
) -> Neighbours:
    """
    Find the entities whose graphs mention one that is not in the source any more. Those
    that are not there either are left out, as are those of a type without a source: they
    cannot be synced.

    :param sources: the sources by entity type, which give the `uid`s
    :param store: the store
    :param iris: reads the addresses back
    :param iri: address of the missing entity
    :raises SourceUnavailableError: if the source is lost
    :raises StoreError: if the store cannot be read
    """
    entities, failures = [], {}
    graphs = await _entity_graphs(store, iris, iri)
    for graph in sorted(graphs):
        entity_type = graphs[graph].kind.value
        if entity_type not in sources:
            continue
        try:
            uid = await sources[entity_type].find_uid(graphs[graph].identifier)
        except SourceUnavailableError:
            raise
        except SourceError as error:
            failures[EntityKey(entity_type, graph)] = str(error)
            continue
        if uid is not None:
            entities.append(EntityKey(entity_type, uid))
    return Neighbours(tuple(entities), failures)


async def _entity_graphs(
        store: RdfStore, iris: PublicIris, iri: str
) -> Dict[str, EntityRef]:
    """Find the graphs that lead to an IRI, directly or through shared objects, by IRI."""
    found: Dict[str, EntityRef] = {}
    pending: Set[str] = {iri}
    seen: Set[str] = set()
    while pending:
        current = pending.pop()
        seen.add(current)
        for graph in await store.graphs_mentioning(current):
            try:
                ref = iris.parse(graph)
            except InvalidIriError:
                continue  # not a graph of this service: left to the full pass
            if not ENTITY_TYPES[ref.kind.value].shared:
                found[graph] = ref
            elif graph not in seen:
                pending.add(graph)
    return found
