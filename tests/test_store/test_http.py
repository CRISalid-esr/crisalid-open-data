import httpx
import pytest
from rdflib import Graph

from app.store.base import StoreError, StoreUnavailableError
from app.store.http import HttpStore
from tests.test_store.test_store import ENCODED, UNIT, graph_of

QUERY_URL = "http://store.invalid/query"
GRAPH_URL = "http://store.invalid/store"


def simulated(answer, graph_url=GRAPH_URL):
    """Build a store whose server is a function, and the list of the requests it gets"""
    requests = []

    def handle(request):
        requests.append(request)
        if isinstance(answer, Exception):
            raise answer
        return answer

    client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    return HttpStore(client, QUERY_URL, graph_url), requests


async def test_replacement_request():
    store, requests = simulated(httpx.Response(204))
    await store.replace_graph(ENCODED, graph_of(ENCODED, name="Équipe"))
    [request] = requests
    assert request.method == "PUT"
    assert str(request.url).startswith(f"{GRAPH_URL}?graph=https%3A%2F%2F")
    # The percent signs of the address are encoded in turn, so that they are not lost
    assert "https%253A%252F%252Fror.org" in str(request.url)
    assert dict(request.url.params) == {"graph": ENCODED}
    assert request.headers["Content-Type"] == "application/n-triples"
    sent = Graph().parse(data=request.content, format="nt")
    assert set(sent) == set(graph_of(ENCODED, name="Équipe"))


async def test_parameters_of_the_store_address_are_kept():
    store, requests = simulated(httpx.Response(204), f"{GRAPH_URL}?repository=a")
    await store.delete_graph(UNIT)
    assert dict(requests[0].url.params) == {"repository": "a", "graph": UNIT}


@pytest.mark.parametrize("status", [200, 204, 404])
async def test_deletion_request(status):
    store, requests = simulated(httpx.Response(status))
    await store.delete_graph(UNIT)
    [request] = requests
    assert (request.method, dict(request.url.params)) == ("DELETE", {"graph": UNIT})


async def test_query_request():
    answer = {"head": {"vars": ["g"]}, "results": {"bindings": [
        {"g": {"type": "uri", "value": UNIT}}, {"g": {"type": "uri", "value": ENCODED}},
    ]}}
    store, requests = simulated(httpx.Response(200, json=answer))
    assert await store.list_graphs() == {UNIT, ENCODED}
    [request] = requests
    assert (request.method, str(request.url)) == ("POST", QUERY_URL)
    assert request.headers["Accept"] == "application/sparql-results+json"
    assert request.content.startswith(b"query=SELECT")


async def operations(store):
    """Yield every operation, not started"""
    yield store.replace_graph(UNIT, graph_of(UNIT))
    yield store.delete_graph(UNIT)
    yield store.has_graph(UNIT)
    yield store.list_graphs()
    yield store.graphs_mentioning(UNIT)
    yield store.find_forbidden("https://data.example.org")


@pytest.mark.parametrize("answer", [
    httpx.Response(500), httpx.Response(503), httpx.Response(401), httpx.Response(403),
    httpx.ReadTimeout("x"), httpx.ConnectError("x"),
])
async def test_unavailable_store(answer):
    async for operation in operations(simulated(answer)[0]):
        with pytest.raises(StoreUnavailableError):
            await operation


async def test_refused_operation():
    async for operation in operations(simulated(httpx.Response(400))[0]):
        with pytest.raises(StoreError) as caught:
            await operation
        assert not isinstance(caught.value, StoreUnavailableError)


@pytest.mark.parametrize("answer", [
    httpx.Response(200, text="<html>"), httpx.Response(200, json=[]),
    httpx.Response(200, json={"results": {"bindings": [{"g": None}]}}),
])
async def test_answer_that_is_not_sparql_results(answer):
    # An unreadable list must not look like an empty one
    with pytest.raises(StoreError):
        await simulated(answer)[0].list_graphs()
