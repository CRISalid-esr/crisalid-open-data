from typing import Dict, List

import httpx
from rdflib import Graph

from app.store.base import SparqlStore, StoreError, StoreUnavailableError

_REFUSED = (401, 403)
_NOT_FOUND = 404


class HttpStore(SparqlStore):
    """
    Any store that implements SPARQL 1.1 Protocol for queries and SPARQL 1.1 Graph Store
    HTTP Protocol for writes.
    """

    def __init__(self, client: httpx.AsyncClient, query_url: str, graph_url: str):
        self._client = client
        self._query_url = httpx.URL(query_url)
        self._graph_url = httpx.URL(graph_url)

    async def replace_graph(self, iri: str, graph: Graph) -> None:
        response = await self._send(
            "PUT", self._address(iri),
            content=graph.serialize(format="nt", encoding="utf-8"),
            headers={"Content-Type": "application/n-triples"},
        )
        _check(response)

    async def delete_graph(self, iri: str) -> None:
        response = await self._send("DELETE", self._address(iri))
        if response.status_code != _NOT_FOUND:
            _check(response)

    async def _select(self, query: str) -> List[Dict[str, str]]:
        response = await self._send(
            "POST", self._query_url,
            data={"query": query}, headers={"Accept": "application/sparql-results+json"},
        )
        _check(response)
        try:
            return [
                {name: term["value"] for name, term in row.items()}
                for row in response.json()["results"]["bindings"]
            ]
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            raise StoreError("The store did not answer with SPARQL results in JSON") from error

    def _address(self, iri: str) -> httpx.URL:
        return self._graph_url.copy_merge_params({"graph": iri})

    async def _send(self, method: str, url: httpx.URL, **options) -> httpx.Response:
        try:
            return await self._client.request(method, url, **options)
        except httpx.HTTPError as error:
            raise StoreUnavailableError(
                f"The store cannot be reached: {type(error).__name__}"
            ) from error


def _check(response: httpx.Response) -> None:
    if response.is_success:
        return
    status = response.status_code
    error = StoreUnavailableError if status in _REFUSED or status >= 500 else StoreError
    raise error(f"The store answered with status {status}")
