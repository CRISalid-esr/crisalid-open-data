import io
import json

import pytest
from loguru import logger
from rdflib import URIRef

from app.config import get_app_settings
from app.logs import configure_logging
from app.mapping.iris import PublicIris
from app.pipeline import Change, InvalidPublicIdError, Pipeline
from app.source.base import SourceError
from app.store.base import StoreUnavailableError
from app.store.memory import MemoryStore
from tests.fakes import FakeSource
from tests.helpers import TODAY, assert_matches, engine, structure
from tests.test_evaluation import EXTERNAL_UID, LAB, SUPPORT, TEAM, UNIV, link

BASE = "https://data.example.org"
LAB_IRI = f"{BASE}/structure/55555555-5555-4555-8555-555555555555"
EXTERNAL_IRI = f"{BASE}/external-structure/uai-0000000X"


class RecordingStore(MemoryStore):
    """Records the writes, and refuses those to one address"""

    def __init__(self):
        super().__init__()
        self.writes = []
        self.refused = None

    async def replace_graph(self, iri, graph):
        if iri == self.refused:
            raise StoreUnavailableError("refused")
        self.writes.append(("replace", iri))
        await super().replace_graph(iri, graph)
        self.writes = self.writes[:len(self.writes) - 1]  # that of delete_graph

    async def delete_graph(self, iri):
        self.writes.append(("delete", iri))
        await super().delete_graph(iri)


def pipeline(source=None, module=None, store=None, people=None):
    """Build a pipeline on fakes, without a source of people by default"""
    sources = {"structure": source or FakeSource()} | ({"person": people} if people else {})
    return Pipeline(
        sources, store or RecordingStore(), engine(module),
        PublicIris(get_app_settings().public_base_iri), lambda: TODAY,
    )


def graph(sync, iri):
    """Get a graph of the store"""
    return sync.store.dataset.graph(URIRef(iri))


async def test_published_with_its_shared_objects():
    sync = pipeline()
    outcome = await sync.sync("structure", LAB)
    assert (outcome.change, outcome.iri) == (Change.ENTERED, LAB_IRI)
    # The shared object comes first: a link never leads to a missing graph
    assert outcome.written == (EXTERNAL_IRI, LAB_IRI)
    assert await sync.store.list_graphs() == {EXTERNAL_IRI, LAB_IRI}
    assert_matches(graph(sync, LAB_IRI), "institution/research_unit.ttl")
    assert_matches(graph(sync, EXTERNAL_IRI), "institution/external_institution.ttl")


async def test_state_of_a_parent_is_read():
    source = FakeSource()
    sync = pipeline(source, "without_support_units")
    await sync.sync("structure", LAB)
    assert SUPPORT in source.reads[1]
    assert_matches(
        graph(sync, LAB_IRI), "institution/research_unit_without_support_unit.ttl"
    )


async def test_failed_read_modifies_nothing():
    source = FakeSource()
    sync = pipeline(source)
    await sync.sync("structure", LAB)
    sync.store.writes.clear()
    source.failing.add(UNIV)
    with pytest.raises(SourceError):
        await sync.sync("structure", LAB)
    assert sync.store.writes == []


async def test_property_removed_in_the_source():
    source = FakeSource()
    sync = pipeline(source)
    await sync.sync("structure", LAB)
    assert "LABEXEMPLE" in graph(sync, LAB_IRI).serialize(format="nt")
    source.change(LAB, short_labels=[])
    outcome = await sync.sync("structure", LAB)
    assert outcome.change is Change.UNCHANGED
    assert "LABEXEMPLE" not in graph(sync, LAB_IRI).serialize(format="nt")


async def test_same_entity_synced_twice():
    sync = pipeline()
    await sync.sync("structure", LAB)
    assert (await sync.sync("structure", LAB)).change is Change.UNCHANGED
    assert_matches(graph(sync, LAB_IRI), "institution/research_unit.ttl")


async def test_entity_leaving_publication():
    source = FakeSource()
    sync = pipeline(source)
    await sync.sync("structure", LAB)
    source.change(LAB, types=["OrganizationUnit"])
    outcome = await sync.sync("structure", LAB)
    assert (outcome.change, outcome.written) == (Change.LEFT, ())
    assert outcome.decision.failed_condition == "STRUCT-01"
    # Shared objects are only removed by the full pass
    assert await sync.store.list_graphs() == {EXTERNAL_IRI}


@pytest.mark.parametrize("fields", [{"types": ["OrganizationUnit"]}, {"public_id": None}])
async def test_entity_never_published(fields):
    source = FakeSource()
    source.change(LAB, **fields)
    sync = pipeline(source)
    outcome = await sync.sync("structure", LAB)
    assert (outcome.change, outcome.decision.published) == (Change.UNCHANGED, False)
    assert sync.store.writes == []


@pytest.mark.parametrize("uid", ["unknown", EXTERNAL_UID])
async def test_no_such_internal_structure(uid):
    sync = pipeline()
    outcome = await sync.sync("structure", uid)
    assert (outcome.change, outcome.decision) == (Change.MISSING, None)
    assert sync.store.writes == []


async def test_graph_of_a_missing_structure_is_removed(logs):
    sync = pipeline()
    await sync.sync("structure", TEAM)
    iri = f"{BASE}/structure/66666666-6666-4666-8666-666666666666"
    for change in (Change.LEFT, Change.MISSING):  # the second time, there is no graph
        outcome = await sync.remove("structure", TEAM, "66666666-6666-4666-8666-666666666666")
        assert (outcome.change, outcome.iri) == (change, iri)
    assert not await sync.store.has_graph(iri)
    assert sync.store.writes.count(("delete", iri)) == 1
    [_, line] = logs()
    assert (line["entity_type"], line["uid"], line["change"]) == ("structure", TEAM, "left")


@pytest.mark.parametrize("public_id", ["", "local-SECRET", "../x"])
async def test_missing_structure_with_an_invalid_public_id(public_id):
    sync = pipeline()
    with pytest.raises(InvalidPublicIdError) as caught:
        await sync.remove("structure", TEAM, public_id)
    assert "SECRET" not in str(caught.value)
    assert sync.store.writes == []


async def test_reference_removed():
    source = FakeSource()
    sync = pipeline(source)
    await sync.sync("structure", LAB)
    source.change(LAB, member_of=[])
    assert (await sync.sync("structure", LAB)).written == (LAB_IRI,)
    assert await sync.store.has_graph(EXTERNAL_IRI)


async def test_reference_not_published():
    source = FakeSource()
    ended = link(source, EXTERNAL_UID) | {"end_date": "2021-12-31"}
    source.change(LAB, member_of=[], part_of=[ended])
    sync = pipeline(source)
    assert (await sync.sync("structure", LAB)).written == (LAB_IRI,)


async def test_external_structures_referring_to_each_other():
    source = FakeSource()
    source.entities["ror-2"] = structure(
        uid="ror-2", public_id=None, external=True, part_of=[link(source, EXTERNAL_UID)]
    )
    source.change(EXTERNAL_UID, part_of=[link(source, "ror-2")])
    outcome = await pipeline(source).sync("structure", LAB)
    assert outcome.written == (f"{BASE}/external-structure/ror-2", EXTERNAL_IRI, LAB_IRI)


async def test_shared_object_that_cannot_be_written():
    sync = pipeline()
    sync.store.refused = EXTERNAL_IRI
    with pytest.raises(StoreUnavailableError):
        await sync.sync("structure", LAB)
    assert await sync.store.list_graphs() == frozenset()


async def test_external_structure_whose_view_fails():
    outcome = await pipeline(module="failing_external_view").sync("structure", LAB)
    assert outcome.written == (LAB_IRI,)


async def test_changes_of_decision_are_logged(logs):
    source = FakeSource()
    sync = pipeline(source)
    await sync.sync("structure", TEAM)
    await sync.sync("structure", TEAM)  # unchanged: nothing at the default level
    source.change(TEAM, types=["OrganizationUnit"])
    await sync.sync("structure", TEAM)
    await sync.sync("structure", TEAM)
    entered, left = logs()
    assert {"time", "level", "message"} < set(entered)
    assert (entered["entity_type"], entered["uid"], entered["change"]) == (
        "structure", TEAM, "entered"
    )
    assert "condition" not in entered
    assert (left["uid"], left["change"], left["condition"]) == (TEAM, "left", "STRUCT-01")


async def test_unchanged_decisions_are_logged_at_debug_level():
    stream = io.StringIO()
    configure_logging(stream, "DEBUG")
    sync = pipeline()
    await sync.sync("structure", TEAM)
    await sync.sync("structure", TEAM)
    logger.remove()
    lines = [json.loads(line) for line in stream.getvalue().splitlines()]
    assert [(line["level"], line["change"]) for line in lines] == [
        ("INFO", "entered"), ("DEBUG", "unchanged")
    ]
