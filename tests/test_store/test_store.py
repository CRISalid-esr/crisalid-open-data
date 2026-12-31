"""
What any store must do. Run in memory by default, or against a real store: see conftest.py
"""
from rdflib import Graph, Literal, URIRef
from rdflib.compare import isomorphic

from app.mapping import cerif
from app.store.memory import MemoryStore

BASE = "https://data.example.org"
UNIT = f"{BASE}/structure/11111111-1111-4111-8111-111111111111"
PARENT = f"{BASE}/structure/22222222-2222-4222-8222-222222222222"
# The identifier is a URL, percent-encoded in the address
ENCODED = f"{BASE}/external-structure/https%3A%2F%2Fror.org%2F0abcdef12%3Fa%3D%C3%A9"


def graph_of(iri, *targets, name="Nom"):
    """Build a small graph with links to other addresses"""
    graph = Graph()
    graph.add((URIRef(iri), cerif.NAME, Literal(name, lang="fr")))
    for target in targets:
        graph.add((URIRef(iri), cerif.IS_PART_OF, URIRef(target)))
    return graph


async def content(store, iri):
    """Read the literal values of a graph through the queries of the store"""
    # pylint: disable=protected-access
    rows = await store._select(
        f"SELECT ?o WHERE {{ GRAPH <{iri}> {{ ?s ?p ?o }} }}"
    )
    return sorted(row["o"] for row in rows)


async def test_replacement_leaves_no_residue(store):
    await store.replace_graph(UNIT, graph_of(UNIT, PARENT, name="Ancien « nom »"))
    assert await content(store, UNIT) == sorted(["Ancien « nom »", PARENT])
    await store.replace_graph(UNIT, graph_of(UNIT, name="Nouveau\n\"nom\""))
    assert await content(store, UNIT) == ["Nouveau\n\"nom\""]


async def test_replacement_leaves_other_graphs(store):
    await store.replace_graph(PARENT, graph_of(PARENT))
    await store.replace_graph(UNIT, graph_of(UNIT))
    await store.delete_graph(UNIT)
    assert await content(store, PARENT) == ["Nom"]


async def test_deleted_graph_is_no_longer_listed(store):
    await store.replace_graph(UNIT, graph_of(UNIT))
    assert await store.has_graph(UNIT)
    await store.delete_graph(UNIT)
    assert not await store.has_graph(UNIT)
    assert await store.list_graphs() == frozenset()


async def test_deletion_of_a_missing_graph(store):
    await store.delete_graph(UNIT)
    assert await store.list_graphs() == frozenset()


async def test_addresses_come_back_unchanged(store):
    await store.replace_graph(UNIT, graph_of(UNIT, ENCODED))
    await store.replace_graph(ENCODED, graph_of(ENCODED))
    assert await store.list_graphs() == {UNIT, ENCODED}
    assert await store.has_graph(ENCODED)
    assert await store.graphs_mentioning(ENCODED) == {UNIT}
    await store.delete_graph(ENCODED)
    assert await store.list_graphs() == {UNIT}


async def test_mentions_exclude_the_graph_itself(store):
    await store.replace_graph(UNIT, graph_of(UNIT, UNIT, PARENT))
    await store.replace_graph(PARENT, graph_of(PARENT, UNIT))
    assert await store.graphs_mentioning(UNIT) == {PARENT}
    assert await store.graphs_mentioning(PARENT) == {UNIT}
    assert await store.graphs_mentioning(ENCODED) == frozenset()


async def test_memory_store_does_not_keep_the_given_graph():
    store, graph = MemoryStore(), graph_of(UNIT)
    await store.replace_graph(UNIT, graph)
    graph.remove((None, None, None))
    assert isomorphic(store.dataset.graph(URIRef(UNIT)), graph_of(UNIT))
