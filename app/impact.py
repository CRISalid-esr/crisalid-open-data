"""
Impact of a change: which internal structures point to another one, and must be synced
again when it enters or leaves publication.

An external structure has no sync of its own. When one points to the changed structure, the
structures that point to it are looked for in its place.
"""
from dataclasses import dataclass, field
from typing import Dict, Set, Tuple

from app.mapping.iris import InvalidIriError, PublicIris
from app.models.public.structure import StructureScope
from app.source.base import SourceError, SourceUnavailableError, StructuresSource
from app.store.base import RdfStore


@dataclass(frozen=True)
class Neighbours:
    """
    The `uid`s of the internal structures found. `failures` gives those that could not be
    identified: the reason, by IRI.
    """
    uids: Tuple[str, ...] = ()
    failures: Dict[str, str] = field(default_factory=dict)


async def neighbours_in_source(source: StructuresSource, uid: str) -> Neighbours:
    """
    Find the structures that point to one that exists

    :param source: the source
    :param uid: `uid` of the structure
    :raises SourceError: if the source cannot be read
    """
    found: Dict[str, None] = {}  # in order
    pending, seen = [uid], {uid}
    while pending:
        for referrer in await source.find_referrers(pending.pop()):
            if not referrer.external:
                found[referrer.uid] = None
            elif referrer.uid not in seen:
                seen.add(referrer.uid)
                pending.append(referrer.uid)
    return Neighbours(tuple(found))


async def neighbours_in_store(
        source: StructuresSource, store: RdfStore, iris: PublicIris, iri: str
) -> Neighbours:
    """
    Find the structures whose graphs mention one that is not in the source any more. Those
    that are not there either are left out: they cannot be synced.

    :param source: the source, which gives the `uid`s
    :param store: the store
    :param iris: reads the addresses back
    :param iri: address of the missing structure
    :raises SourceUnavailableError: if the source is lost
    :raises StoreError: if the store cannot be read
    """
    uids, failures = [], {}
    for graph, public_id in sorted((await _internal_graphs(store, iris, iri)).items()):
        try:
            uid = await source.find_uid(public_id)
        except SourceUnavailableError:
            raise
        except SourceError as error:
            failures[graph] = str(error)
            continue
        if uid is not None:
            uids.append(uid)
    return Neighbours(tuple(uids), failures)


async def _internal_graphs(store: RdfStore, iris: PublicIris, iri: str) -> Dict[str, str]:
    """Find the graphs of internal structures that lead to an IRI: `public_id`s by IRI."""
    found: Dict[str, str] = {}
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
            if ref.scope is StructureScope.INTERNAL:
                found[graph] = ref.identifier
            elif graph not in seen:
                pending.add(graph)
    return found
