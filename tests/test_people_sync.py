"""
Sync of people, on the synthetic institution
"""
import pytest

from app.pipeline import Change
from app.source.base import SourceError
from app.source.people import GraphQLPeople
from tests.fakes import FakePeople, FakeSource
from tests.helpers import assert_matches, person
from tests.test_evaluation import EXTERNAL_UID, LAB, UNIV
from tests.test_impact import AUTHOR, DOCTORAL, HOSTED, MEMBER
from tests.test_pipeline import BASE, EXTERNAL_IRI, graph, pipeline
from tests.test_source.test_people import client_of, row

AUTHOR_ID = "a1111111-1111-4111-8111-111111111111"
AUTHOR_IRI = f"{BASE}/person/{AUTHOR_ID}"
MEMBER_IRI = f"{BASE}/person/a2222222-2222-4222-8222-222222222222"
HOSTED_IRI = f"{BASE}/person/a4444444-4444-4444-8444-444444444444"


@pytest.mark.parametrize("uid, iri, expected", [
    (AUTHOR, AUTHOR_IRI, "person_author"), (MEMBER, MEMBER_IRI, "person_member"),
])
async def test_person_published(uid, iri, expected):
    sync = pipeline(people=FakePeople())
    outcome = await sync.sync("person", uid)
    assert (outcome.change, outcome.iri, outcome.written) == (Change.ENTERED, iri, (iri,))
    assert_matches(graph(sync, iri), f"institution/{expected}.ttl")


async def test_state_of_the_structures_is_read():
    """The labels given by the links are not enough: the unit itself is not published"""
    source = FakeSource()
    source.change(LAB, types=["OrganizationUnit"])
    sync = pipeline(source, people=FakePeople())
    outcome = await sync.sync("person", MEMBER)
    assert outcome.decision.failed_condition == "PERS-01"
    assert sync.sources["person"].reads == [[MEMBER]] and [LAB, UNIV] in source.reads


async def test_person_refused(logs):
    people = FakePeople()
    sync = pipeline(people=people)
    await sync.sync("person", HOSTED)
    people.change(HOSTED, has_documents=False)
    outcome = await sync.sync("person", HOSTED)
    assert (outcome.change, outcome.written) == (Change.LEFT, ())
    assert not await sync.store.has_graph(HOSTED_IRI)
    line = logs()[-1]
    assert (line["entity_type"], line["uid"], line["change"], line["condition"]) == (
        "person", HOSTED, "left", "PERS-01"
    )
    assert "Exemple" not in str(logs())


async def test_person_never_published():
    sync = pipeline(people=FakePeople())
    outcome = await sync.sync("person", DOCTORAL)
    assert (outcome.change, outcome.decision.failed_condition) == (Change.UNCHANGED, "PERS-01")
    assert sync.store.writes == []


async def test_external_employer():
    sync = pipeline(people=FakePeople())
    outcome = await sync.sync("person", HOSTED)
    # Before the link to it
    assert outcome.written == (EXTERNAL_IRI, HOSTED_IRI)
    assert_matches(graph(sync, EXTERNAL_IRI), "institution/external_institution.ttl")
    assert_matches(graph(sync, HOSTED_IRI), "institution/person_hosted.ttl")


async def test_invalid_data():
    client = client_of(row(uid=AUTHOR, public_id=AUTHOR_ID, display_name=["HIDDEN"]))
    sync = pipeline(people=FakePeople())
    await sync.sync("person", AUTHOR)
    sync.store.writes.clear()
    sync.sources["person"] = GraphQLPeople(client)
    with pytest.raises(SourceError, match=AUTHOR) as caught:
        await sync.sync("person", AUTHOR)
    assert "HIDDEN" not in str(caught.value)
    assert sync.store.writes == [] and await sync.store.has_graph(AUTHOR_IRI)


async def test_external_person():
    people = FakePeople({"ext": person(uid="ext", external=True, has_documents=True)})
    sync = pipeline(people=people)
    outcome = await sync.sync("person", "ext")
    assert (outcome.change, outcome.decision) == (Change.MISSING, None)
    assert sync.store.writes == []


async def test_person_deleted(logs):
    people = FakePeople()
    sync = pipeline(people=people)
    await sync.sync("person", AUTHOR)
    del people.entities[AUTHOR]
    assert (await sync.sync("person", AUTHOR)).change is Change.MISSING
    outcome = await sync.remove("person", AUTHOR, AUTHOR_ID)
    assert (outcome.change, outcome.iri) == (Change.LEFT, AUTHOR_IRI)
    assert not await sync.store.has_graph(AUTHOR_IRI)
    line = logs()[-1]
    assert (line["entity_type"], line["uid"], line["change"]) == ("person", AUTHOR, "left")


async def test_person_with_the_uid_of_a_structure():
    people = FakePeople({LAB: person(uid=LAB, public_id=AUTHOR_ID, has_documents=True)})
    sync = pipeline(people=people)
    await sync.sync("person", LAB)
    assert await sync.store.list_graphs() == {AUTHOR_IRI}


async def test_shared_structure_has_the_same_graph_whoever_writes_it():
    sync = pipeline(people=FakePeople())
    await sync.sync("structure", LAB)
    before = set(graph(sync, EXTERNAL_IRI).triples((None, None, None)))
    assert EXTERNAL_UID in EXTERNAL_IRI and before
    await sync.sync("person", HOSTED)
    assert_matches(graph(sync, EXTERNAL_IRI), "institution/external_institution.ttl")
