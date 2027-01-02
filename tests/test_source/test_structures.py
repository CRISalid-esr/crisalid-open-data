from datetime import date

import pytest

from app.source.base import SourceError
from app.source.structures import GraphQLStructures
from tests.fakes import FakeSource
from tests.helpers import EXTERNAL, PARENT, PUBLIC_ID, institution


def row(**fields):
    """Build a structure as the GraphQL API gives it"""
    return {
        "uid": "local-SECRET", "public_id": PUBLIC_ID, "external": False,
        "types": ["OrganizationUnit", "Unit", "ResearchUnit"], "national_type": "UMR",
        "long_labels": [{"language": "fr", "value": "Laboratoire"}],
        "short_labels": [], "descriptions": [],
        "identifiers": [{"type": "nns", "value": "000000000A"}],
        "part_ofConnection": {"edges": []}, "member_ofConnection": {"edges": []},
    } | fields


class FakeClient:
    """Answers with the given rows, by page when the query asks for one"""

    def __init__(self, rows, max_page=None, root="organizationUnits"):
        self.rows, self.max_page, self.root = rows, max_page, root
        self.queries, self.variables = [], []

    async def query(self, query, variables):
        """Record the query and its variables, and answer"""
        self.queries.append(query)
        self.variables.append(variables)
        rows = self.rows
        if "limit" in variables:
            size = min(variables["limit"], self.max_page or variables["limit"])
            rows = rows[variables["offset"]:variables["offset"] + size]
        return {self.root: rows}


def source_of(*rows, **options):
    """Build a source on the given rows"""
    return GraphQLStructures(FakeClient(list(rows), **options), page_size=2)


@pytest.mark.parametrize("max_page", [None, 1])
@pytest.mark.parametrize("count", [0, 1, 2, 5])
async def test_list_over_several_pages(count, max_page):
    rows = [{"uid": f"local-{number}", "external": False} for number in range(count)]
    uids = await source_of(*rows, max_page=max_page).list_uids()
    assert uids == tuple(item["uid"] for item in rows)


async def test_list_sets_external_structures_aside():
    source = source_of(
        {"uid": "a", "external": None}, {"uid": "b"}, {"uid": "c", "external": True},
        {"uid": "d", "external": False}, {"uid": "a", "external": None},
    )
    assert await source.list_uids() == ("a", "b", "d")


async def test_full_read():
    source = source_of(row(
        part_ofConnection={"edges": [{
            "node": PARENT, "properties": {"start_date": None, "end_date": "2021-12-31"},
        }]},
        member_ofConnection={"edges": [{
            "node": EXTERNAL | {"public_id": None},
            "properties": {
                "position": "main_supervision", "start_date": "2020-01-01", "end_date": None,
            },
        }]},
    ))
    structures = await source.read(["local-SECRET", "unknown"])
    assert source._client.variables == [  # pylint: disable=protected-access
        {"uids": ["local-SECRET", "unknown"]}
    ]
    assert list(structures) == ["local-SECRET"]
    structure = structures["local-SECRET"]
    assert structure.public_id == PUBLIC_ID and structure.national_type == "UMR"
    assert structure.types == ("OrganizationUnit", "Unit", "ResearchUnit")
    assert structure.long_labels[0].value == "Laboratoire"
    assert structure.identifiers[0].type == "nns"
    [inclusion], [membership] = structure.part_of, structure.member_of
    assert inclusion.target.model_dump() == PARENT
    assert (inclusion.start_date, inclusion.end_date) == (None, date(2021, 12, 31))
    assert membership.target.external and membership.target.uid == EXTERNAL["uid"]
    assert membership.position == "main_supervision"
    assert (membership.start_date, membership.end_date) == (date(2020, 1, 1), None)


async def test_unknown_uid():
    assert await source_of().read(["unknown"]) == {}


async def test_missing_external_means_internal():
    structures = await source_of(row(external=None)).read(["local-SECRET"])
    assert structures["local-SECRET"].external is False


@pytest.mark.parametrize("fields", [
    {"external": "HIDDEN"},
    {"long_labels": [{"language": "fr", "value": ["HIDDEN"]}]},
    {"identifiers": None},
    {"part_ofConnection": None},
    {"member_ofConnection": {"edges": [{"node": None, "properties": {"position": "HIDDEN"}}]}},
    {"part_ofConnection": {"edges": [{
        "node": PARENT, "properties": {"start_date": "HIDDEN", "end_date": None},
    }]}},
])
async def test_invalid_data_names_the_structure_only(fields):
    with pytest.raises(SourceError, match="local-SECRET") as caught:
        await source_of(row(**fields)).read(["local-SECRET"])
    assert "HIDDEN" not in str(caught.value)
    assert caught.value.__cause__ is None


async def test_search_by_public_id():
    source = source_of({"uid": "a", "external": None})
    assert await source.find_uid(PUBLIC_ID) == "a"
    assert await source_of().find_uid(PUBLIC_ID) is None
    # An external structure is never published at the address of an internal one
    assert await source_of({"uid": "a", "external": True}).find_uid(PUBLIC_ID) is None
    with pytest.raises(SourceError):
        await source_of({"uid": "a"}, {"uid": "b"}).find_uid(PUBLIC_ID)


async def test_fake_source_gives_the_fixture():
    source, expected = FakeSource(), institution()
    assert await source.read(expected) == expected
    assert set(await source.list_uids()) == set(expected) - {"uai-0000000X"}
    assert await source.read(["unknown"]) == {}
    assert await source.find_uid(PUBLIC_ID) == "local-SECRET-UNIV"
    assert await source.find_uid("unknown") is None


@pytest.mark.parametrize("max_page", [None, 1])
@pytest.mark.parametrize("count", [0, 1, 5])
async def test_referrers_over_several_pages(count, max_page):
    rows = [{"uid": f"local-{number}", "external": number == 1} for number in range(count)]
    source = source_of(*rows, max_page=max_page)
    referrers = await source.find_referrers("structure", "parent")
    assert [(item.uid, item.external) for item in referrers] == [
        (item["uid"], item["external"]) for item in rows
    ]
    variables = source._client.variables  # pylint: disable=protected-access
    assert {item["uid"] for item in variables} == {"parent"}


async def test_invalid_referrer():
    with pytest.raises(SourceError, match="local-SECRET") as caught:
        await source_of({"uid": "local-SECRET", "external": "HIDDEN"}).find_referrers("structure", "parent")
    assert "HIDDEN" not in str(caught.value)


@pytest.mark.parametrize("uid, expected", [
    # Through a membership, then through an inclusion
    ("local-SECRET-SUPPORT", {"local-SECRET-LAB"}),
    ("local-SECRET-LAB", {"local-SECRET-TEAM"}),
    ("local-SECRET-UNIV", {"local-SECRET-ADMIN", "local-SECRET-SUPPORT", "local-SECRET-LAB"}),
    ("local-SECRET-TEAM", set()),
    ("unknown", set()),
])
async def test_referrers_in_the_fake_source(uid, expected):
    assert {item.uid for item in await FakeSource().find_referrers("structure", uid)} == expected


@pytest.mark.parametrize("entity_type, requests", [
    ("structure", 1), ("external-structure", 1), ("person", 0), ("unknown", 0),
])
async def test_only_structures_have_referrers(entity_type, requests):
    for source in (source_of(), FakeSource()):
        assert await source.find_referrers(entity_type, "parent") == ()
    client = source_of()._client  # pylint: disable=protected-access
    await GraphQLStructures(client).find_referrers(entity_type, "parent")
    assert len(client.variables) == requests
