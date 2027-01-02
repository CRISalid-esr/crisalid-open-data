"""
The whole chain, from source fixtures to triples, on a synthetic institution and its people
"""
import pytest

from app.config import get_app_settings
from app.evaluation import LoadedEntities, load
from app.mapping import people as people_mapping
from app.mapping import structures as structures_mapping
from app.mapping.iris import PublicIris
from app.rules.engine import EXTERNAL
from tests.fakes import FakePeople, FakeSource
from tests.helpers import PARENT_PUBLIC_ID, TODAY, assert_matches, engine, person
from tests.test_structure_chain import EXPECTED as EXPECTED_STRUCTURES

AUTHOR, MEMBER = "local-SECRET-AUTHOR", "local-SECRET-MEMBER"
DOCTORAL, HOSTED = "local-SECRET-DOCTORAL", "local-SECRET-HOSTED"
EXPECTED = {AUTHOR: "person_author", MEMBER: "person_member", HOSTED: "person_hosted"}
LAB = "local-SECRET-LAB"


async def evaluate(entity_type, uid, sources, module=None):
    """Load an entity alone, and decide"""
    loaded = LoadedEntities(engine(module), await load(sources, entity_type, uid), TODAY)
    return loaded.publish(entity_type, uid)


def fake_sources():
    """Build the sources of the institution and of its people"""
    return {"structure": FakeSource(), "person": FakePeople()}


async def convert_institution(module=None):
    """Decide and convert everything, and return the graphs of what is published by uid"""
    sources, graphs = fake_sources(), {}
    iris = PublicIris(get_app_settings().public_base_iri)
    for entity_type, mapping in (("structure", structures_mapping), ("person", people_mapping)):
        for uid in sources[entity_type].entities:
            view = (await evaluate(entity_type, uid, sources, module)).view
            if view:
                graphs[uid] = mapping.to_triples(view, iris)
    return graphs


async def test_default_rules():
    graphs = await convert_institution()
    assert set(graphs) == set(EXPECTED_STRUCTURES) | set(EXPECTED)
    for uid, name in (EXPECTED_STRUCTURES | EXPECTED).items():
        assert_matches(graphs[uid], f"institution/{name}.ttl")


async def test_excluded_unit():
    graphs = await convert_institution("without_mixed_units")
    # The member was only published through the unit
    assert set(graphs) == (set(EXPECTED_STRUCTURES) | {AUTHOR, HOSTED}) - {LAB}
    assert_matches(graphs[AUTHOR], "institution/person_author_without_unit.ttl")
    assert_matches(graphs[HOSTED], "institution/person_hosted.ttl")
    assert not [graph for graph in graphs.values() if PARENT_PUBLIC_ID in text(graph)]


def text(graph):
    """Serialize a graph"""
    return graph.serialize(format="nt")


async def test_no_local_data_in_the_triples():
    sources = fake_sources()
    entities = [item for source in sources.values() for item in source.entities.values()]
    secrets = {item.uid for item in entities if not item.external} | {
        identifier.value for item in entities for identifier in item.identifiers
        if identifier.type in ("local", "eppn", "oscar")
    }
    assert len(secrets) == 22
    for graph in (await convert_institution()).values():
        content = text(graph)
        assert "SECRET" not in content and not [item for item in secrets if item in content]
        assert "TECH_ADMIN" not in content and "FUNC_ADMIN" not in content


async def test_structures_do_not_mention_people():
    graphs = await convert_institution()
    assert all("/person/" not in text(graphs[uid]) for uid in EXPECTED_STRUCTURES)
    assert all("/person/" in text(graphs[uid]) for uid in EXPECTED)


async def test_external_person():
    sources = fake_sources()
    sources["person"].entities["ext"] = person(uid="ext", external=True, has_documents=True)
    decision = (await evaluate("person", "ext", sources)).decision
    assert (decision.published, decision.failed_condition) == (False, EXTERNAL)


async def test_same_uid():
    sources = fake_sources()
    sources["person"].entities[LAB] = person(uid=LAB)
    assert (await evaluate("structure", LAB, sources)).decision.published
    assert not (await evaluate("person", LAB, sources)).decision.published


async def test_structure_depending_on_a_person():
    decision = (await evaluate(
        "structure", LAB, fake_sources(), "structures_asking_about_people"
    )).decision
    assert (decision.published, decision.failed_condition, decision.error) == (
        False, "P1-STRUCT-10", "EvaluationError"
    )
