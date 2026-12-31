"""
Access to the triple store. No SPARQL leaves this package.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, FrozenSet, List, Tuple

from rdflib import Graph

from app.store import queries


class StoreError(Exception):
    """The store refused an operation."""


class StoreUnavailableError(StoreError):
    """The store cannot be reached, or cannot answer: the next operations would fail too."""


@dataclass(frozen=True, order=True)
class Violation:
    """
    Forbidden data found in the store: the name of the check, and the graph that holds the
    data. The graph is empty when its own IRI is what must not be repeated.
    """
    check: str
    graph: str = ""


class RdfStore(ABC):
    """The named graphs of a triple store."""

    @abstractmethod
    async def replace_graph(self, iri: str, graph: Graph) -> None:
        """Replace the whole content of a named graph, in a single operation."""

    @abstractmethod
    async def delete_graph(self, iri: str) -> None:
        """Delete a named graph. It is not an error if there is none."""

    @abstractmethod
    async def has_graph(self, iri: str) -> bool:
        """Tell whether a named graph exists."""

    @abstractmethod
    async def list_graphs(self) -> FrozenSet[str]:
        """List the IRIs of all the named graphs."""

    @abstractmethod
    async def graphs_mentioning(self, iri: str) -> FrozenSet[str]:
        """List the other graphs that have an IRI as an object."""

    @abstractmethod
    async def find_forbidden(self, base_iri: str) -> Tuple[Violation, ...]:
        """
        Look for data that must never be public, whatever the rules and the conversion did

        :param base_iri: base of the public addresses
        :return: what was found, without the forbidden values
        """


class SparqlStore(RdfStore):
    """Reads shared by the stores that answer SPARQL queries."""

    @abstractmethod
    async def _select(self, query: str) -> List[Dict[str, str]]:
        """Run a SELECT query and return its rows."""

    async def has_graph(self, iri: str) -> bool:
        return bool(await self._select(queries.graph_exists(iri)))

    async def list_graphs(self) -> FrozenSet[str]:
        return await self._graphs(queries.LIST_GRAPHS)

    async def graphs_mentioning(self, iri: str) -> FrozenSet[str]:
        return await self._graphs(queries.graphs_mentioning(iri))

    async def find_forbidden(self, base_iri: str) -> Tuple[Violation, ...]:
        violations = set()
        for check, query in queries.forbidden_data(base_iri).items():
            for graph in await self._graphs(query):
                hidden = queries.is_forbidden_address(graph, base_iri)
                violations.add(Violation(check, "" if hidden else graph))
        return tuple(sorted(violations))

    async def _graphs(self, query: str) -> FrozenSet[str]:
        return frozenset(row["g"] for row in await self._select(query))
