import pytest

from app.impact import Neighbours, neighbours_in_source, neighbours_in_store
from app.source.base import SourceError
from tests.fakes import FakeSource
from tests.helpers import structure
from tests.test_evaluation import EXTERNAL_UID, LAB, SUPPORT, TEAM, UNIV, link
from tests.test_pipeline import BASE, LAB_IRI, pipeline

ADMIN = "local-SECRET-ADMIN"
UNIV_IRI = f"{BASE}/structure/11111111-1111-4111-8111-111111111111"
TEAM_IRI = f"{BASE}/structure/66666666-6666-4666-8666-666666666666"


def through_external_structures(loop=False):
    """Build a source where the lab points to the university through two external structures"""
    source = FakeSource()
    source.structures["ror-2"] = structure(
        uid="ror-2", public_id=None, external=True, part_of=[link(source, UNIV)]
    )
    source.change(EXTERNAL_UID, part_of=[link(source, "ror-2")])
    if loop:
        source.change("ror-2", member_of=[link(source, EXTERNAL_UID)])
    source.change(LAB, member_of=[link(source, EXTERNAL_UID)])
    return source


async def in_store(sync, iri):
    """Look for neighbours in the store of a pipeline"""
    return await neighbours_in_store(sync.source, sync.store, sync.iris, iri)


async def filled(source):
    """Build a pipeline whose store holds everything"""
    sync = pipeline(source)
    for uid in await source.list_uids():
        await sync.sync(uid)
    return sync


async def test_neighbours_in_the_source():
    source = FakeSource()
    assert set((await neighbours_in_source(source, UNIV)).uids) == {ADMIN, SUPPORT, LAB}
    assert await neighbours_in_source(source, TEAM) == Neighbours()


async def test_neighbours_in_the_store():
    sync = await filled(FakeSource())
    assert set((await in_store(sync, UNIV_IRI)).uids) == {ADMIN, SUPPORT, LAB}
    assert await in_store(sync, TEAM_IRI) == Neighbours()


@pytest.mark.parametrize("loop", [False, True])
async def test_external_structures_are_gone_through(loop):
    source = through_external_structures(loop)
    sync = await filled(source)
    expected = {ADMIN, SUPPORT, LAB}
    assert set((await neighbours_in_source(source, UNIV)).uids) == expected
    assert set((await in_store(sync, UNIV_IRI)).uids) == expected


async def test_graph_whose_structure_no_longer_exists():
    source = FakeSource()
    sync = await filled(source)
    del source.structures[LAB]
    assert set((await in_store(sync, UNIV_IRI)).uids) == {ADMIN, SUPPORT}


async def test_graph_whose_structure_cannot_be_identified():
    class Ambiguous(FakeSource):
        """Fails on the public_id of the lab"""
        async def find_uid(self, public_id):
            if public_id in LAB_IRI:
                raise SourceError("ambiguous")
            return await super().find_uid(public_id)

    found = await in_store(await filled(Ambiguous()), UNIV_IRI)
    assert set(found.uids) == {ADMIN, SUPPORT}
    assert found.failures == {LAB_IRI: "ambiguous"}
