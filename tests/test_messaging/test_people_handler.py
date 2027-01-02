"""
Handling of the signals that concern people: their own, and those of their structures
"""
import pytest
from rdflib import RDF

from app.mapping import cerif
from app.messaging.handler import NeighboursError, SignalHandler
from app.messaging.signals import Action, Signal
from app.source.base import SourceError
from tests.fakes import FakePeople, FakeSource
from tests.helpers import assert_matches, person
from tests.test_evaluation import LAB, TEAM, UNIV
from tests.test_impact import AUTHOR, HOSTED, MEMBER, TEAM_IRI, UNIV_IRI, filled
from tests.test_messaging.test_handler import UNPUBLISHED, Clock, mentions, updated
from tests.test_people_sync import AUTHOR_ID, AUTHOR_IRI, HOSTED_IRI, MEMBER_IRI
from tests.test_pipeline import LAB_IRI, graph, pipeline

ORCID = "0000-0002-1825-0097"


def about(uid, action=Action.UPDATED, public_id=None):
    """Build a signal about a person"""
    return Signal(entity_type="person", action=action, uid=uid, public_id=public_id)


async def before_publication(uid=LAB):
    """Build a store where a structure is not published, which the source then publishes"""
    source = FakeSource()
    source.change(uid, **UNPUBLISHED)
    sync = await filled(source, FakePeople())
    source.entities[uid] = FakeSource().entities[uid]
    return sync


async def test_person_updated():
    people = FakePeople()
    sync = await filled(FakeSource(), people)
    assert not mentions(sync, MEMBER_IRI, ORCID)
    people.change(MEMBER, identifiers=[{"type": "orcid", "value": ORCID}])
    await SignalHandler(sync).handle(about(MEMBER))
    assert mentions(sync, MEMBER_IRI, ORCID)


async def test_unchanged_person():
    sync = pipeline(people=FakePeople())
    await SignalHandler(sync).handle(about(AUTHOR, Action.UNCHANGED), redelivered=True)
    assert [source.reads for source in sync.sources.values()] == [[], []]
    assert [source.referrer_reads for source in sync.sources.values()] == [[], []]
    assert sync.store.writes == []


@pytest.mark.parametrize("redelivered", [False, True])
async def test_external_person(redelivered):
    people = FakePeople()
    people.entities["ext"] = person(uid="ext", external=True, has_documents=True)
    sync = await filled(FakeSource(), people)
    sync.store.writes.clear()
    await SignalHandler(sync).handle(about("ext"), redelivered)
    assert sync.store.writes == []


async def test_person_deleted():
    people = FakePeople()
    sync = await filled(FakeSource(), people)
    del people.entities[AUTHOR]
    before = await sync.store.list_graphs()
    await SignalHandler(sync).handle(about(AUTHOR, Action.DELETED, AUTHOR_ID))
    assert await sync.store.list_graphs() == before - {AUTHOR_IRI}


async def test_unit_entering_publication():
    sync = await before_publication()
    # The member has no document and belongs to no doctoral school
    assert not await sync.store.has_graph(MEMBER_IRI)
    assert not mentions(sync, AUTHOR_IRI, LAB_IRI)
    await SignalHandler(sync).handle(updated())
    assert_matches(graph(sync, MEMBER_IRI), "institution/person_member.ttl")
    assert_matches(graph(sync, AUTHOR_IRI), "institution/person_author.ttl")
    assert mentions(sync, TEAM_IRI, LAB_IRI)


async def test_unit_leaving_publication():
    source = FakeSource()
    sync = await filled(source, FakePeople())
    source.change(LAB, **UNPUBLISHED)
    await SignalHandler(sync).handle(updated())
    assert_matches(graph(sync, AUTHOR_IRI), "institution/person_author_without_unit.ttl")
    assert not await sync.store.has_graph(MEMBER_IRI)
    assert await sync.store.graphs_mentioning(LAB_IRI) == frozenset()


async def test_unit_deleted():
    source = FakeSource()
    sync = await filled(source, FakePeople())
    public_id = source.entities[LAB].public_id
    del source.entities[LAB]
    await SignalHandler(sync).handle(updated(action=Action.DELETED, public_id=public_id))
    assert await sync.store.has_graph(AUTHOR_IRI)
    assert not await sync.store.has_graph(MEMBER_IRI)
    assert await sync.store.graphs_mentioning(LAB_IRI) == frozenset()


async def test_employer_leaving_publication():
    source = FakeSource()
    sync = await filled(source, FakePeople())
    assert mentions(sync, MEMBER_IRI, UNIV_IRI)
    source.change(UNIV, **UNPUBLISHED)
    await SignalHandler(sync).handle(updated(UNIV))
    assert await sync.store.has_graph(MEMBER_IRI)
    assert await sync.store.graphs_mentioning(UNIV_IRI) == frozenset()


def director():
    """People with an author whose only link is a responsibility in the university"""
    univ = FakeSource().entities[UNIV]
    people = FakePeople()
    people.change(HOSTED, employments=[], responsibilities=[{
        "target": {"uid": UNIV, "public_id": univ.public_id, "types": univ.types},
        "position": {"generic_code": "P00"},
    }])
    return people


async def test_structure_with_a_director_entering_publication():
    source, people = FakeSource(), director()
    source.change(UNIV, **UNPUBLISHED)
    sync = await filled(source, people)
    assert await sync.store.has_graph(HOSTED_IRI) and not mentions(sync, HOSTED_IRI, UNIV_IRI)
    source.entities[UNIV] = FakeSource().entities[UNIV]
    await SignalHandler(sync).handle(updated(UNIV))
    assert mentions(sync, HOSTED_IRI, UNIV_IRI)
    assert (None, RDF.type, cerif.RESPONSIBILITY) in graph(sync, HOSTED_IRI)


async def test_structure_with_a_director_leaving_publication():
    source = FakeSource()
    sync = await filled(source, director())
    assert mentions(sync, HOSTED_IRI, UNIV_IRI)
    source.change(UNIV, **UNPUBLISHED)
    await SignalHandler(sync).handle(updated(UNIV))
    assert await sync.store.has_graph(HOSTED_IRI)
    assert (None, RDF.type, cerif.RESPONSIBILITY) not in graph(sync, HOSTED_IRI)
    assert await sync.store.graphs_mentioning(UNIV_IRI) == frozenset()


async def test_decision_unchanged():
    sync = await filled(FakeSource(), FakePeople())
    sync.sources["person"].reads.clear()
    await SignalHandler(sync).handle(updated())
    assert sync.sources["person"].reads == []
    assert sync.sources["person"].referrer_reads == []


async def test_process_killed_before_the_members_are_synced():
    sync = await before_publication()
    await sync.sync("structure", LAB)  # then the process stops
    assert not await sync.store.has_graph(MEMBER_IRI)
    await SignalHandler(sync).handle(updated(), redelivered=True)
    assert await sync.store.has_graph(MEMBER_IRI)
    assert mentions(sync, AUTHOR_IRI, LAB_IRI)


async def test_store_lost_before_the_members_are_synced():
    sync = await before_publication()
    sync.store.refused = MEMBER_IRI
    clock = Clock(lambda: setattr(sync.store, "refused", None))
    await SignalHandler(sync, clock.sleep).handle(updated())
    assert clock.waits == [1] and await sync.store.has_graph(MEMBER_IRI)


async def test_failing_member_does_not_prevent_the_others(logs):
    sync = await before_publication()
    people = sync.sources["person"]
    people.failing.add(AUTHOR)
    with pytest.raises(NeighboursError):
        await SignalHandler(sync).handle(updated())
    assert await sync.store.has_graph(MEMBER_IRI) and mentions(sync, TEAM_IRI, LAB_IRI)
    [line] = [line for line in logs() if line["level"] == "ERROR"]
    assert (line["entity_type"], line["uid"]) == ("person", AUTHOR)


async def test_failure_of_the_person():
    people = FakePeople()
    sync = await filled(FakeSource(), people)
    people.failing.add(HOSTED)
    with pytest.raises(SourceError):
        await SignalHandler(sync).handle(about(HOSTED))
    assert await sync.store.has_graph(HOSTED_IRI)


async def test_person_with_the_uid_of_the_structure():
    sync = await before_publication()
    sync.sources["person"].entities[LAB] = person(uid=LAB, has_documents=True)
    sync.sources["person"].reads.clear()
    await SignalHandler(sync).handle(updated())
    assert mentions(sync, TEAM_IRI, LAB_IRI)
    assert [LAB] not in sync.sources["person"].reads
    assert [TEAM] in sync.sources["structure"].reads
