from datetime import date

import pytest

from app.source.base import SourceError
from app.source.people import GraphQLPeople
from tests.fakes import FakePeople
from tests.helpers import EXTERNAL, PARENT, PARENT_PUBLIC_ID, PUBLIC_ID, people, person
from tests.test_source.test_structures import FakeClient

INTERNAL_ONLY = "OR: [{ external_EQ: false }, { external_EQ: null }]"
UNIT = PARENT | {"types": ["OrganizationUnit", "Unit", "ResearchUnit"]}
EMPLOYER = EXTERNAL | {"public_id": None, "types": ["OrganizationUnit", "Institution"]}
NO_DATES = {"start_date": None, "end_date": None}


def row(**fields):
    """Build a person as the GraphQL API gives it"""
    return {
        "uid": "local-SECRET", "public_id": PUBLIC_ID, "external": False,
        "display_name": "Camille Exemple", "has_documents": True,
        "names": [{
            "first_names": [{"language": "fr", "value": "Camille"}],
            "last_names": [{"language": None, "value": "Exemple"}],
        }],
        "identifiers": [{"type": "orcid", "value": "0000-0002-1825-0097"}],
        "membershipsConnection": {"edges": []}, "employmentsConnection": {"edges": []},
        "responsibilities": [],
    } | fields


def responsibility(**fields):
    """Build a responsibility as the GraphQL API gives it"""
    return NO_DATES | {
        "labels": [], "organization": [UNIT], "position": [{"generic_code": "D30", "labels": []}],
    } | fields


def edges(node, **properties):
    """Build a connection with a single link"""
    return {"edges": [{"node": node, "properties": NO_DATES | properties}]}


def client_of(*rows, **options):
    """Build a client that answers with the given rows"""
    return FakeClient(list(rows), root="people", **options)


def source_of(*rows, **options):
    """Build a source on the given rows"""
    return GraphQLPeople(client_of(*rows, **options), page_size=2)


@pytest.mark.parametrize("max_page", [None, 1])
@pytest.mark.parametrize("count", [0, 1, 2, 5])
async def test_list_over_several_pages(count, max_page):
    rows = [{"uid": f"local-{number}", "external": False} for number in range(count)]
    uids = await source_of(*rows, max_page=max_page).list_uids()
    assert uids == tuple(item["uid"] for item in rows)


async def test_external_people_are_left_out_twice():
    client = client_of(
        {"uid": "a", "external": None}, {"uid": "b"}, {"uid": "c", "external": True},
        {"uid": "d", "external": False},
    )
    source = GraphQLPeople(client)
    assert await source.list_uids() == ("a", "b", "d")
    assert [item.uid for item in await source.find_referrers("structure", "x")] == ["a", "b", "d"]
    assert all(INTERNAL_ONLY in query for query in client.queries)


async def test_search_by_public_id():
    client = client_of({"uid": "a", "external": None})
    assert await GraphQLPeople(client).find_uid(PUBLIC_ID) == "a"
    assert client.variables == [{"public_id": PUBLIC_ID}]
    assert await source_of().find_uid(PUBLIC_ID) is None
    assert await source_of({"uid": "a", "external": True}).find_uid(PUBLIC_ID) is None
    with pytest.raises(SourceError, match="people"):
        await source_of({"uid": "a"}, {"uid": "b"}).find_uid(PUBLIC_ID)


async def test_full_read():
    client = client_of(row(
        membershipsConnection=edges(UNIT, start_date="2020-01-01"),
        employmentsConnection=edges(EMPLOYER, position_code="MCF", end_date="2021-12-31"),
    ))
    found = await GraphQLPeople(client).read(["local-SECRET", "unknown"])
    assert client.variables == [{"uids": ["local-SECRET", "unknown"]}]
    assert list(found) == ["local-SECRET"]
    subject = found["local-SECRET"]
    assert (subject.public_id, subject.external) == (PUBLIC_ID, False)
    assert subject.display_name == "Camille Exemple" and subject.has_documents
    [name], [identifier] = subject.names, subject.identifiers
    assert (name.first_names[0].value, name.first_names[0].language) == ("Camille", "fr")
    assert (name.last_names[0].value, name.last_names[0].language) == ("Exemple", None)
    assert (identifier.type, identifier.value) == ("orcid", "0000-0002-1825-0097")
    [membership], [employment] = subject.memberships, subject.employments
    assert membership.target.model_dump() == UNIT | {"types": tuple(UNIT["types"])}
    assert membership.target.public_id == PARENT_PUBLIC_ID
    assert (membership.start_date, membership.end_date) == (date(2020, 1, 1), None)
    assert employment.target.model_dump() == EMPLOYER | {"types": tuple(EMPLOYER["types"])}
    assert employment.position_code == "MCF"
    assert (employment.start_date, employment.end_date) == (None, date(2021, 12, 31))


async def test_responsibilities():
    own = {"language": "fr", "value": "Directrice par intérim"}
    of_position = {"language": None, "value": "Direction"}
    found = await source_of(row(responsibilities=[
        responsibility(
            start_date="2019-09-01", end_date="2023-08-31", labels=[own],
            position=[{"generic_code": "D30", "labels": [of_position]}],
        ),
        responsibility(
            organization=[EMPLOYER], position=[{"generic_code": "TECH_ADMIN", "labels": []}]
        ),
    ])).read(["local-SECRET"])
    first, second = found["local-SECRET"].responsibilities
    assert first.target.model_dump() == UNIT | {"types": tuple(UNIT["types"])}
    assert (first.start_date, first.end_date) == (date(2019, 9, 1), date(2023, 8, 31))
    assert [item.model_dump() for item in first.labels] == [own]
    assert first.position.generic_code == "D30"
    assert [item.model_dump() for item in first.position.labels] == [of_position]
    # Sorting codes out is left to the public view
    assert second.target.uid == EMPLOYER["uid"] and second.position.generic_code == "TECH_ADMIN"
    assert (second.start_date, second.end_date, second.labels) == (None, None, ())


async def test_no_responsibility():
    assert (await source_of(row()).read(["local-SECRET"]))["local-SECRET"].responsibilities == ()


async def test_referrers_include_holders_of_responsibilities():
    client = client_of({"uid": "a", "external": False})
    await GraphQLPeople(client).find_referrers("structure", "x")
    links = ("memberships_SOME", "employments_SOME", "responsibilities_SOME")
    assert all(link in client.queries[0] for link in links)


@pytest.mark.parametrize("field", ["validated", "recorded_by", "local_code", "category", "source"])
async def test_unused_data_is_not_requested(field):
    client = client_of(row())
    await GraphQLPeople(client).read(["local-SECRET"])
    assert field not in client.queries[0]


async def test_unknown_uid():
    assert await source_of().read(["unknown"]) == {}


async def test_missing_external_means_internal():
    found = await source_of(row(external=None)).read(["local-SECRET"])
    assert found["local-SECRET"].external is False


@pytest.mark.parametrize("fields", [
    {"external": "HIDDEN"},
    {"display_name": ["HIDDEN"]},
    {"has_documents": None},
    {"has_documents": "HIDDEN"},
    {"names": [{"first_names": "HIDDEN", "last_names": []}]},
    {"names": [{"first_names": [], "last_names": [{"language": "fr", "value": ["HIDDEN"]}]}]},
    {"identifiers": [{"type": "orcid", "value": ["HIDDEN"]}]},
    {"identifiers": None},
    {"membershipsConnection": None},
    {"membershipsConnection": edges(None)},
    {"membershipsConnection": edges(UNIT, start_date="HIDDEN")},
    {"membershipsConnection": edges(PARENT)},  # without labels
    {"employmentsConnection": None},
    {"employmentsConnection": edges(UNIT, position_code=["HIDDEN"])},
    {"employmentsConnection": edges(UNIT, end_date="HIDDEN")},
    {"employmentsConnection": edges(UNIT | {"types": "HIDDEN"})},
    {"responsibilities": None},
    {"responsibilities": [None]},
    *({"responsibilities": [responsibility(), responsibility(**fields)]} for fields in (
        {"organization": []},
        {"organization": None},
        {"organization": [UNIT, UNIT | {"uid": "HIDDEN"}]},
        {"organization": [PARENT]},  # without labels
        {"position": []},
        {"position": None},
        {"position": [{"generic_code": "HIDDEN", "labels": []}] * 2},
        {"position": [{"generic_code": ["HIDDEN"], "labels": []}]},
        {"labels": [{"language": "fr", "value": ["HIDDEN"]}]},
        {"start_date": "HIDDEN"},
    )),
])
async def test_invalid_data_names_the_person_only(fields):
    with pytest.raises(SourceError, match="person local-SECRET") as caught:
        await source_of(row(**fields)).read(["local-SECRET"])
    message = str(caught.value)
    assert not [text for text in ("HIDDEN", "Camille", "0000", PUBLIC_ID) if text in message]
    assert caught.value.__cause__ is None


@pytest.mark.parametrize("name", ["has_documents", "membershipsConnection", "responsibilities"])
async def test_missing_field(name):
    incomplete = row()
    del incomplete[name]
    with pytest.raises(SourceError, match="local-SECRET"):
        await source_of(incomplete).read(["local-SECRET"])


@pytest.mark.parametrize("entity_type", ["structure", "external-structure"])
@pytest.mark.parametrize("max_page", [None, 1])
async def test_referrers_over_several_pages(entity_type, max_page):
    rows = [{"uid": f"local-{number}", "external": False} for number in range(5)]
    client = client_of(*rows, max_page=max_page)
    referrers = await GraphQLPeople(client, page_size=2).find_referrers(entity_type, "parent")
    assert [item.uid for item in referrers] == [item["uid"] for item in rows]
    assert {item["uid"] for item in client.variables} == {"parent"}


@pytest.mark.parametrize("entity_type", ["person", "unknown"])
async def test_only_structures_have_referrers(entity_type):
    client = client_of(row())
    assert await GraphQLPeople(client).find_referrers(entity_type, "parent") == ()
    assert client.queries == []


async def test_fake_source_gives_the_fixture():
    source, expected = FakePeople(), people()
    assert await source.read(expected) == expected
    assert set(await source.list_uids()) == set(expected)
    assert await source.read(["unknown"]) == {}
    assert await source.find_uid("a1111111-1111-4111-8111-111111111111") == "local-SECRET-AUTHOR"
    assert await source.find_uid("unknown") is None


async def test_fake_source_leaves_external_people_out():
    source = FakePeople()
    source.change("local-SECRET-MEMBER", external=True)
    assert "local-SECRET-MEMBER" not in await source.list_uids()
    assert await source.find_uid("a2222222-2222-4222-8222-222222222222") is None
    found = await source.find_referrers("structure", "local-SECRET-UNIV")
    assert found and "local-SECRET-MEMBER" not in [item.uid for item in found]


async def test_holder_of_a_responsibility_in_the_fake_source():
    source = FakePeople({"holder": person(uid="holder", responsibilities=[
        {"target": UNIT, "position": {"generic_code": "D30"}}
    ])})
    assert [item.uid for item in await source.find_referrers("structure", UNIT["uid"])] == ["holder"]
    assert await source.find_referrers("structure", "unknown") == ()


@pytest.mark.parametrize("entity_type, uid, expected", [
    ("structure", "local-SECRET-LAB", {"AUTHOR", "MEMBER", "DOCTORAL"}),
    ("structure", "local-SECRET-UNIV", {"MEMBER", "AUTHOR", "DOCTORAL"}),
    ("structure", "local-SECRET-ADMIN", {"HOSTED"}),
    ("external-structure", "uai-0000000X", {"HOSTED"}),
    ("structure", "unknown", set()),
    ("person", "local-SECRET-LAB", set()),
])
async def test_referrers_in_the_fake_source(entity_type, uid, expected):
    found = await FakePeople().find_referrers(entity_type, uid)
    assert {item.uid.removeprefix("local-SECRET-") for item in found} == expected
