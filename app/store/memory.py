from typing import Dict, List

from rdflib import Dataset, Graph, URIRef

from app.store.base import SparqlStore


class MemoryStore(SparqlStore):
    """A store in memory, which runs the same queries as a real one."""

    def __init__(self) -> None:
        self.dataset = Dataset()

    async def replace_graph(self, iri: str, graph: Graph) -> None:
        await self.delete_graph(iri)
        target = self.dataset.graph(URIRef(iri))
        for triple in graph:
            target.add(triple)

    async def delete_graph(self, iri: str) -> None:
        self.dataset.remove_graph(URIRef(iri))

    async def _select(self, query: str) -> List[Dict[str, str]]:
        return [
            {str(name): str(value) for name, value in row.asdict().items()}
            for row in self.dataset.query(query)
        ]
