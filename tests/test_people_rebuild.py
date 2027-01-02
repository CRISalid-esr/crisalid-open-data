"""
Full pass on the synthetic institution and its people
"""
from dataclasses import replace

import pytest

from app.rebuild import FullPass
from app.store.dry_run import DryRunStore
from tests.fakes import FakePeople, FakeSource
from tests.helpers import assert_matches, person
from tests.test_evaluation import LAB
from tests.test_impact import AUTHOR, DOCTORAL, HOSTED, MEMBER, UNIV_IRI
from tests.test_people_chain import EXPECTED as EXPECTED_PEOPLE
from tests.test_people_sync import AUTHOR_IRI, HOSTED_IRI, MEMBER_IRI
from tests.test_pipeline import EXTERNAL_IRI, LAB_IRI, RecordingStore, graph, pipeline
from tests.test_rebuild import UNKNOWN_IRI, full_pass, store_with
from tests.test_structure_chain import EXPECTED as EXPECTED_STRUCTURES

PEOPLE_IRIS = {AUTHOR_IRI, MEMBER_IRI, HOSTED_IRI}


def address(sync, uid):
    """Find the address of an entity, whatever its type"""
    for entity_type, source in sync.sources.items():
        entity = source.entities.get(uid)
        if entity:
            kind, identifier = entity_type, entity.public_id
            if entity.external:
                kind, identifier = "external-structure", uid
            return f"{sync.iris.base}/{kind}/{identifier}"
    raise KeyError(uid)


async def test_whole_institution():
    store = RecordingStore()
    summary, _ = await full_pass(store=store, people=FakePeople())
    # Succeeding includes the control queries
    assert summary.succeeded and summary.deleted == 0 and summary.violations == ()
    sync = pipeline(store=store, people=FakePeople())
    expected = EXPECTED_STRUCTURES | EXPECTED_PEOPLE
    assert len(await store.list_graphs()) == len(expected)
    for uid, name in expected.items():
        assert_matches(graph(sync, address(sync, uid)), f"institution/{name}.ttl")
    people = summary.entities["person"]
    assert (people.published, people.refused, people.failed) == (3, {"PERS-01": 1}, 0)

    # Then again, really or not: nothing changes
    for again in (store, DryRunStore(store)):
        second, lines = await full_pass(
            store=again, people=FakePeople(), dry_run=again is not store
        )
        assert second == summary
        assert not [line for line in lines if line.startswith(("delete", "fail"))]
        assert all("(unchanged)" in line for line in lines if not line.startswith("write"))
    for uid, name in expected.items():
        assert_matches(graph(sync, address(sync, uid)), f"institution/{name}.ttl")


async def test_dry_run_on_an_empty_store():
    store = RecordingStore()
    summary, lines = await full_pass(
        store=DryRunStore(store), people=FakePeople(), dry_run=True
    )
    assert store.writes == [] and summary.succeeded
    assert f"publish person {AUTHOR} (entered)" in lines
    assert f"refuse person {DOCTORAL} (unchanged) PERS-01" in lines
    assert {f"write {iri}" for iri in PEOPLE_IRIS} <= set(lines)


async def test_person_that_became_publishable():
    people, store = FakePeople(), RecordingStore()
    people.change(HOSTED, has_documents=False)
    await full_pass(store=store, people=people)
    assert not await store.has_graph(HOSTED_IRI)
    people.change(HOSTED, has_documents=True)
    await full_pass(store=store, people=people)
    assert await store.has_graph(HOSTED_IRI)


async def test_external_structure_referred_to_by_a_person_only():
    source, store = FakeSource(), RecordingStore()
    source.change(LAB, member_of=[])
    await full_pass(source, store, people=FakePeople())
    assert await store.has_graph(EXTERNAL_IRI)
    # Then by nobody
    people = FakePeople()
    people.change(HOSTED, employments=[])
    await full_pass(source, store, people=people)
    assert not await store.has_graph(EXTERNAL_IRI)


async def test_external_people():
    people, store = FakePeople(), RecordingStore()
    people.entities["ext"] = person(uid="ext", external=True, has_documents=True)
    summary, lines = await full_pass(store=store, people=people)
    counts = summary.entities["person"]
    assert counts.published + sum(counts.refused.values()) == 4
    assert not [line for line in lines if " ext " in line]
    assert ["ext"] not in people.reads


async def test_person_who_became_external():
    people, store = FakePeople(), RecordingStore()
    await full_pass(store=store, people=people)
    people.change(AUTHOR, external=True)
    summary, _ = await full_pass(store=store, people=people)
    assert summary.deleted == 1 and not await store.has_graph(AUTHOR_IRI)


async def test_structures_come_first():
    """A link never leads to a missing graph, whatever the order of the sources"""
    store = RecordingStore()
    sync = pipeline(store=store, people=FakePeople())
    await FullPass(replace(sync, sources=dict(reversed(sync.sources.items())))).run()
    written = [iri for _, iri in store.writes]
    first_person = min(written.index(iri) for iri in PEOPLE_IRIS)
    assert max(written.index(iri) for iri in (UNIV_IRI, LAB_IRI)) < first_person


async def test_one_failing_person():
    people, store = FakePeople(), RecordingStore()
    await full_pass(store=store, people=people)
    people.failing.add(MEMBER)
    summary, lines = await full_pass(store=store, people=people)
    assert not summary.succeeded and summary.stopped is None
    assert summary.entities["person"].failed == 1 and summary.entities["person"].published == 2
    assert await store.has_graph(MEMBER_IRI)
    assert f"fail person {MEMBER}: Invalid data" in lines


async def test_source_lost_among_people():
    people = FakePeople()
    store = await store_with(MEMBER_IRI, UNKNOWN_IRI)
    people.available_reads = 1
    summary, _ = await full_pass(store=store, people=people)
    assert summary.stopped and {MEMBER_IRI, UNKNOWN_IRI} <= await store.list_graphs()


async def test_no_person_in_the_source():
    store = RecordingStore()
    await full_pass(store=store, people=FakePeople())
    before = await store.list_graphs()
    store.writes.clear()
    source = FakeSource()
    summary, _ = await full_pass(source, store, people=FakePeople({}))
    assert "person" in summary.stopped and not summary.succeeded
    assert store.writes == [] and await store.list_graphs() == before
    assert source.reads == []


@pytest.mark.parametrize("iri", [LAB_IRI, AUTHOR_IRI, UNKNOWN_IRI])
async def test_no_structure_in_the_source(iri):
    store = await store_with(iri)
    summary, _ = await full_pass(FakeSource({}), store, people=FakePeople())
    assert "structure" in summary.stopped and not summary.succeeded
    assert store.writes == []


@pytest.mark.parametrize("people", [FakePeople(), FakePeople({})])
async def test_first_pass_with_people(people):
    store = RecordingStore()
    await full_pass(store=store)
    summary, _ = await full_pass(store=store, people=people)
    assert summary.succeeded and summary.deleted == 0
    assert await store.has_graph(AUTHOR_IRI) is bool(people.entities)


async def test_people_held_back():
    store = RecordingStore()
    await full_pass(store=store, people=FakePeople())
    summary, _ = await full_pass(
        store=store, module="holding_people_back", people=FakePeople()
    )
    assert summary.succeeded and not PEOPLE_IRIS & await store.list_graphs()
    assert summary.entities["person"].refused == {"CORE-NO-RULE": 4}
    assert summary.entities["structure"].published == 6
