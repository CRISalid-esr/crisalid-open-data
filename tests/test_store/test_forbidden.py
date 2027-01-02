import pytest
from rdflib import DCTERMS, RDF, BNode, Graph, Literal, URIRef

from app.config import get_app_settings
from app.mapping import cerif
from app.models.public.person import ResponsibilityCode
from app.store import queries
from app.store.base import Violation
from tests.helpers import institution
from tests.test_store.test_store import BASE, ENCODED, PARENT, UNIT, graph_of
from tests.test_people_chain import convert_institution
from tests.test_structure_chain import convert_all

LOCAL_ADDRESS = f"{BASE}/structure/local-SECRET"
PERSON = f"{BASE}/person/99999999-9999-4999-8999-999999999999"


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


async def test_graphs_of_the_institution_and_its_people(store):
    graphs = (await convert_institution()).values()
    assert len(graphs) == 10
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


@pytest.mark.parametrize("iri", [f"{BASE}/person/local-SECRET", f"{PERSON}-SECRET"])
async def test_address_of_a_person(store, iri):
    assert await check(store, (PERSON, graph_of(PERSON))) == ()
    assert await check(store, (iri, graph_of(iri))) == (Violation(queries.INTERNAL_ADDRESS, ""),)


@pytest.mark.parametrize("suffix", ["/SECRET", "?SECRET", "-SECRET"])
async def test_address_that_only_starts_with_a_public_id(store, suffix):
    graph = graph_of(UNIT)
    graph.add((URIRef(UNIT + suffix), RDF.type, cerif.ORGANISATION_UNIT))
    assert await check(store, (UNIT, graph)) == (Violation(queries.INTERNAL_ADDRESS, UNIT),)


@pytest.mark.parametrize("value", [
    "SECRET", "local:SECRET", "xrnsr:SECRET", "rnsr", "uai:", "eppn:SECRET",
    "oscar:SECRET", "idhal:SECRET",
])
async def test_identifier_of_an_unexpected_type(store, value):
    violations = await check(store, (UNIT, with_identifier(value)))
    assert violations == (Violation(queries.LOCAL_IDENTIFIER, UNIT),)


@pytest.mark.parametrize("value", [
    "rnsr:000000000A", "uai:0000000X", "siren:000000000", "idref:00000000X",
    "idhals:prenom-nom", "idhali:0", "scopus:00000000", "orcid:0",
])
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


def with_link(iri, rdf_class, *actors, codes=()):
    """
    Build a graph with a link that has the given actors, and a position for each code, None
    for a position without any
    """
    graph, node = graph_of(iri), BNode()
    graph.add((node, RDF.type, rdf_class))
    graph.add((node, cerif.INVOLVES_ACTOR_IN, URIRef(iri)))
    for actor in actors:
        graph.add((node, cerif.HAS_ACTOR, URIRef(actor)))
    for code in codes:
        position = BNode()
        graph.add((node, cerif.HAS_POSITION, position))
        graph.add((position, RDF.type, cerif.POSITION))
        if code:
            graph.add((position, cerif.POSITION_CODE, Literal(code)))
    return graph


@pytest.mark.parametrize("rdf_class, codes", [
    (cerif.MEMBERSHIP, ()), (cerif.EMPLOYMENT, ()), (cerif.RESPONSIBILITY, ("D30",)),
])
@pytest.mark.parametrize("owner", [PERSON, UNIT, ENCODED])
async def test_owner_of_a_link(store, owner, rdf_class, codes):
    other = (PARENT, graph_of(PARENT))
    valid = with_link(owner, rdf_class, owner, codes=codes)
    assert await check(store, other, (owner, valid)) == ()
    for actors in [(PARENT,), (), (owner, PARENT)]:
        violations = await check(
            store, (owner, with_link(owner, rdf_class, *actors, codes=codes))
        )
        assert violations == (Violation(queries.WRONG_OWNER, owner),)


async def test_link_in_the_graph_of_another_entity_next_to_a_valid_one(store):
    graph = with_link(UNIT, cerif.MEMBERSHIP, UNIT) + with_link(UNIT, cerif.MEMBERSHIP, PERSON)
    violations = await check(store, (PERSON, graph_of(PERSON)), (UNIT, graph))
    assert violations == (Violation(queries.WRONG_OWNER, UNIT),)


@pytest.mark.parametrize("code", [item.value for item in ResponsibilityCode])
async def test_accepted_code_of_a_responsibility(store, code):
    graph = with_link(PERSON, cerif.RESPONSIBILITY, PERSON, codes=[code])
    assert await check(store, (PERSON, graph)) == ()


@pytest.mark.parametrize("codes", [
    ["TECH_ADMIN"], ["SECRET"], ["D30/SECRET"], ["d30"], [None], [],
    ["D30", "TECH_ADMIN"], ["D30", None],
])
async def test_other_code_of_a_responsibility(store, codes):
    graph = with_link(PERSON, cerif.RESPONSIBILITY, PERSON, codes=codes)
    # Next to a valid one
    graph += with_link(PERSON, cerif.RESPONSIBILITY, PERSON, codes=["D30"])
    assert await check(store, (PERSON, graph)) == (
        Violation(queries.WRONG_RESPONSIBILITY, PERSON),
    )


@pytest.mark.parametrize("rdf_class, code", [
    (cerif.MEMBERSHIP, "main_supervision"), (cerif.MEMBERSHIP, None),
    (cerif.EMPLOYMENT, "MCF"), (cerif.EMPLOYMENT, None),
])
async def test_codes_of_other_links_are_not_those_of_responsibilities(store, rdf_class, code):
    graph = with_link(PERSON, rdf_class, PERSON, codes=[code])
    assert await check(store, (PERSON, graph)) == ()
