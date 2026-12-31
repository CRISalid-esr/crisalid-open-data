from typing import FrozenSet, Set, Tuple

from rdflib import Graph

from app.store.base import RdfStore, Violation
from app.store.memory import MemoryStore


class DryRunStore(RdfStore):
    """
    Shows another store as it would be after the writes, which stay in memory. The other
    store is only read.
    """

    def __init__(self, store: RdfStore):
        self._store = store
        self._written = MemoryStore()
        self._hidden: Set[str] = set()  # graphs replaced or deleted

    def to_trig(self) -> str:
        """Serialize the graphs that would be written, in TriG."""
        return self._written.dataset.serialize(format="trig")

    async def replace_graph(self, iri: str, graph: Graph) -> None:
        self._hidden.add(iri)
        await self._written.replace_graph(iri, graph)

    async def delete_graph(self, iri: str) -> None:
        self._hidden.add(iri)
        await self._written.delete_graph(iri)

    async def has_graph(self, iri: str) -> bool:
        return await (self._written if iri in self._hidden else self._store).has_graph(iri)

    async def list_graphs(self) -> FrozenSet[str]:
        return (await self._store.list_graphs() - self._hidden) | await self._written.list_graphs()

    async def graphs_mentioning(self, iri: str) -> FrozenSet[str]:
        unchanged = await self._store.graphs_mentioning(iri) - self._hidden
        return unchanged | await self._written.graphs_mentioning(iri)

    async def find_forbidden(self, base_iri: str) -> Tuple[Violation, ...]:
        # The checks are about what is public, and a dry run changes nothing in it
        return await self._store.find_forbidden(base_iri)
