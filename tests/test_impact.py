import pytest

from app.impact import Neighbours, neighbours_in_source, neighbours_in_store
from app.models.keys import EntityKey
from app.source.base import SourceError
from tests.fakes import FakePeople, FakeSource
from tests.helpers import person, structure
from tests.test_evaluation import EXTERNAL_UID, LAB, SUPPORT, TEAM, UNIV, link
from tests.test_pipeline import BASE, LAB_IRI, pipeline
from tests.test_store.test_store import graph_of

ADMIN = "local-SECRET-ADMIN"
UNIV_IRI = f"{BASE}/structure/11111111-1111-4111-8111-111111111111"
TEAM_IRI = f"{BASE}/structure/66666666-6666-4666-8666-666666666666"


def through_external_structures(loop=False):
    """Build a source where the lab points to the university through two external structures"""
    source = FakeSource()
    source.entities["ror-2"] = structure(
        uid="ror-2", public_id=None, external=True, part_of=[link(source, UNIV)]
    )
    source.change(EXTERNAL_UID, part_of=[link(source, "ror-2")])
    if loop:
        source.change("ror-2", member_of=[link(source, EXTERNAL_UID)])
    source.change(LAB, member_of=[link(source, EXTERNAL_UID)])
    return source


def uids(neighbours):
    """The `uid`s found, all those of structures"""
    assert {key.entity_type for key in neighbours.entities} <= {"structure"}
    return {key.uid for key in neighbours.entities}


async def in_store(sync, iri):
    """Look for neighbours in the store of a pipeline"""
    return await neighbours_in_store(sync.sources, sync.store, sync.iris, iri)


async def filled(source, people=None, module=None):
    """Build a pipeline whose store holds everything"""
    sync = pipeline(source, module, people=people)
    for entity_type, entities in sync.sources.items():
        for uid in await entities.list_uids():
            await sync.sync(entity_type, uid)
    return sync


async def test_neighbours_in_the_source():
    source = FakeSource()
    assert uids(await neighbours_in_source({"structure": source}, "structure", UNIV)) == {ADMIN, SUPPORT, LAB}
    assert await neighbours_in_source({"structure": source}, "structure", TEAM) == Neighbours()


async def test_neighbours_in_the_store():
    sync = await filled(FakeSource())
    assert uids(await in_store(sync, UNIV_IRI)) == {ADMIN, SUPPORT, LAB}
    assert await in_store(sync, TEAM_IRI) == Neighbours()


@pytest.mark.parametrize("loop", [False, True])
async def test_external_structures_are_gone_through(loop):
    source = through_external_structures(loop)
    sync = await filled(source)
    expected = {ADMIN, SUPPORT, LAB}
    assert uids(await neighbours_in_source({"structure": source}, "structure", UNIV)) == expected
    assert uids(await in_store(sync, UNIV_IRI)) == expected


async def test_graph_whose_structure_no_longer_exists():
    source = FakeSource()
    sync = await filled(source)
    del source.entities[LAB]
    assert uids(await in_store(sync, UNIV_IRI)) == {ADMIN, SUPPORT}


async def test_graph_whose_structure_cannot_be_identified():
    class Ambiguous(FakeSource):
        """Fails on the public_id of the lab"""
        async def find_uid(self, public_id):
            if public_id in LAB_IRI:
                raise SourceError("ambiguous")
            return await super().find_uid(public_id)

    found = await in_store(await filled(Ambiguous()), UNIV_IRI)
    assert uids(found) == {ADMIN, SUPPORT}
    assert found.failures == {EntityKey("structure", LAB_IRI): "ambiguous"}


async def test_graph_of_a_type_without_a_source():
    sync = await filled(FakeSource())
    person_iri = f"{BASE}/person/99999999-9999-4999-8999-999999999999"
    await sync.store.replace_graph(person_iri, graph_of(person_iri, UNIV_IRI))
    # Nothing is looked for through it either
    await sync.store.replace_graph(TEAM_IRI, graph_of(TEAM_IRI, person_iri))
    found = await in_store(sync, UNIV_IRI)
    assert uids(found) == {ADMIN, SUPPORT, LAB} and not found.failures


AUTHOR, MEMBER = "local-SECRET-AUTHOR", "local-SECRET-MEMBER"
DOCTORAL, HOSTED = "local-SECRET-DOCTORAL", "local-SECRET-HOSTED"


def both_sources(source=None):
    """Build the sources of the institution and of its people"""
    return {"structure": source or FakeSource(), "person": FakePeople()}


async def people_around(sources, uid):
    """Find the people who point to a structure, in the order and with the repetitions given"""
    found = (await neighbours_in_source(sources, "structure", uid)).entities
    return [key.uid for key in found if key.entity_type == "person"]


async def test_members_employees_and_holders_of_responsibilities():
    assert set(await people_around(both_sources(), LAB)) == {AUTHOR, MEMBER, DOCTORAL}
    # Structures are found too
    found = (await neighbours_in_source(both_sources(), "structure", UNIV)).entities
    assert set(found) == {
        EntityKey("structure", ADMIN), EntityKey("structure", SUPPORT),
        EntityKey("structure", LAB), EntityKey("person", MEMBER),
        EntityKey("person", AUTHOR), EntityKey("person", DOCTORAL),
    }


async def test_person_linked_both_ways():
    sources = both_sources()
    employment = sources["person"].entities[MEMBER].employments[0].model_dump()
    sources["person"].change(MEMBER, memberships=[{"target": employment["target"]}])
    assert (await people_around(sources, UNIV)).count(MEMBER) == 1


@pytest.mark.parametrize("loop", [False, True])
async def test_person_reached_through_external_structures(loop):
    sources = both_sources(through_external_structures(loop))
    assert HOSTED not in await people_around(both_sources(), UNIV)
    assert set(await people_around(sources, UNIV)) == {MEMBER, HOSTED, AUTHOR, DOCTORAL}


async def test_person_with_the_uid_of_a_structure():
    sources = both_sources()
    sources["person"].entities[LAB] = person(uid=LAB)
    found = (await neighbours_in_source(sources, "structure", LAB)).entities
    assert EntityKey("structure", TEAM) in found and EntityKey("person", LAB) not in found
    # Nothing points to the person
    assert await neighbours_in_source(sources, "person", LAB) == Neighbours()


async def test_people_in_the_store():
    sync = await filled(FakeSource(), FakePeople())
    # The doctoral student has no graph
    assert set((await in_store(sync, LAB_IRI)).entities) == {
        EntityKey("structure", TEAM), EntityKey("person", AUTHOR), EntityKey("person", MEMBER),
    }
