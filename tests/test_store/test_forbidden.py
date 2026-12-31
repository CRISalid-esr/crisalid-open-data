import pytest
from rdflib import DCTERMS, RDF, BNode, Graph, Literal, URIRef

from app.config import get_app_settings
from app.mapping import cerif
from app.store import queries
from app.store.base import Violation
from tests.helpers import institution
from tests.test_store.test_store import BASE, ENCODED, PARENT, UNIT, graph_of
from tests.test_structure_chain import convert_all

LOCAL_ADDRESS = f"{BASE}/structure/local-SECRET"


async def check(store, *graphs):
    """Write graphs, given with their addresses, and look for forbidden data"""
    for iri, graph in graphs:
        await store.replace_graph(iri, graph)
    violations = await store.find_forbidden(BASE)
    assert "SECRET" not in str(violations)
    return violations


def with_identifier(value, rdf_class=cerif.LOCAL_AGENT_IDENTIFIER):
    """Build the graph of a unit with a local identifier"""
    graph, node = graph_of(UNIT), BNode()
    graph.add((URIRef(UNIT), cerif.HAS_IDENTIFIER, node))
    graph.add((node, RDF.type, rdf_class))
    graph.add((node, cerif.LOCAL_ID, Literal(value)))
    return graph


async def test_graphs_of_the_institution(store):
    assert get_app_settings().public_base_iri == BASE
    graphs = convert_all(institution()).values()
    assert len(graphs) == 7
    assert await check(store, *((str(graph.identifier), graph) for graph in graphs)) == ()


async def test_empty_store(store):
    assert await check(store) == ()


@pytest.mark.parametrize("target", [PARENT, ENCODED])
async def test_link_to_an_object_without_a_graph(store, target):
    violations = await check(store, (UNIT, graph_of(UNIT, target)))
    assert violations == (Violation(queries.DEAD_LINK, UNIT),)
    assert await check(store, (target, graph_of(target))) == ()


async def test_address_of_an_internal_structure_in_a_link(store):
    violations = await check(
        store, (UNIT, graph_of(UNIT, LOCAL_ADDRESS)), (LOCAL_ADDRESS, graph_of(PARENT))
    )
    # The address of the second graph is itself what must not be repeated
    assert violations == (
        Violation(queries.INTERNAL_ADDRESS, ""), Violation(queries.INTERNAL_ADDRESS, UNIT),
    )


@pytest.mark.parametrize("suffix", ["/SECRET", "?SECRET", "-SECRET"])
async def test_address_that_only_starts_with_a_public_id(store, suffix):
    graph = graph_of(UNIT)
    graph.add((URIRef(UNIT + suffix), RDF.type, cerif.ORGANISATION_UNIT))
    assert await check(store, (UNIT, graph)) == (Violation(queries.INTERNAL_ADDRESS, UNIT),)


@pytest.mark.parametrize("value", ["SECRET", "local:SECRET", "xrnsr:SECRET", "rnsr", "uai:"])
async def test_identifier_of_an_unexpected_type(store, value):
    violations = await check(store, (UNIT, with_identifier(value)))
    assert violations == (Violation(queries.LOCAL_IDENTIFIER, UNIT),)


@pytest.mark.parametrize("value", ["rnsr:000000000A", "uai:0000000X", "siren:000000000"])
async def test_identifier_of_a_public_type(store, value):
    assert await check(store, (UNIT, with_identifier(value))) == ()


@pytest.mark.parametrize("predicate", [
    DCTERMS.identifier, URIRef("https://crisalid.org/ns/uid"),
    URIRef("http://purl.org/dc/terms/type2"),
])
async def test_property_outside_the_model(store, predicate):
    graph: Graph = graph_of(UNIT)
    graph.add((URIRef(UNIT), predicate, Literal("SECRET")))
    assert await check(store, (UNIT, graph)) == (Violation(queries.UNKNOWN_PROPERTY, UNIT),)
