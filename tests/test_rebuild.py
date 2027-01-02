import pytest
from rdflib.compare import isomorphic

from app.mapping.iris import PublicIris
from app.rebuild import FullPass
from app.source.base import SourceError
from app.store import queries
from app.store.base import StoreError, StoreUnavailableError, Violation
from app.store.dry_run import DryRunStore
from app.store.memory import MemoryStore
from tests.fakes import FakeSource
from tests.helpers import engine, structure
from tests.test_evaluation import EXTERNAL_UID, LAB, SUPPORT, TEAM, UNIV, link
from tests.test_pipeline import BASE, EXTERNAL_IRI, LAB_IRI, RecordingStore, graph, pipeline
from tests.test_store.test_store import graph_of

ORPHAN_ID = "99999999-9999-4999-8999-999999999999"
ORPHAN_IRI = f"{BASE}/structure/{ORPHAN_ID}"
UNKNOWN_IRI = "https://former.example.org/structure/11111111-1111-4111-8111-111111111111"
PERSON_IRI = f"{BASE}/person/{ORPHAN_ID}"
OTHER_EXTERNAL_IRI = f"{BASE}/external-structure/ror-2"


async def full_pass(source=None, store=None, module=None, dry_run=False, people=None):
    """Run a full pass on fakes, and return its summary and its report"""
    lines = []
    sync = pipeline(source, module, store, people)
    summary = await FullPass(sync, lines.append, dry_run).run()
    return summary, lines


async def store_with(*iris, store=None):
    """Build a store that already holds a small graph at each address"""
    store = store or RecordingStore()
    for iri in iris:
        await store.replace_graph(iri, graph_of(iri))
    store.writes.clear()
    return store


async def test_every_structure_is_synced():
    store = RecordingStore()
    summary, _ = await full_pass(store=store)
    assert summary.succeeded and summary.deleted == 0
    assert len(await store.list_graphs()) == 7
    assert summary.entities["structure"].published == 6
    assert summary.entities["external-structure"].published == 1


async def test_external_structure_nobody_refers_to():
    source, store = FakeSource(), RecordingStore()
    source.change(LAB, member_of=[])
    await full_pass(source, store)
    assert not await store.has_graph(EXTERNAL_IRI)


async def test_published_graphs_stay_available():
    store = RecordingStore()
    await full_pass(store=store)
    store.writes.clear()
    await full_pass(store=store)
    assert {operation for operation, _ in store.writes} == {"replace"}


async def test_one_failing_structure():
    source = FakeSource()
    store = await store_with(LAB_IRI, ORPHAN_IRI)
    source.failing.add(LAB)
    summary, lines = await full_pass(source, store)
    assert not summary.succeeded and summary.stopped is None
    # The team needs the state of the laboratory
    assert summary.entities["structure"].failed == 2
    assert summary.entities["structure"].published == 4
    assert await store.has_graph(LAB_IRI)
    assert not await store.has_graph(ORPHAN_IRI)
    assert f"fail structure {LAB}: Invalid data" in lines


async def test_unexpected_error_hides_its_message(monkeypatch):
    sync = pipeline()

    async def fail(_iri):
        raise RuntimeError("SECRET")

    monkeypatch.setattr(sync.store, "has_graph", fail)
    lines = []
    summary = await FullPass(sync, lines.append).run()
    assert summary.entities["structure"].failed == 6
    assert "RuntimeError" in lines[0] and "RuntimeError: SECRET" not in lines[0]


@pytest.mark.parametrize("reads", [0, 4])
async def test_source_lost_during_the_pass(reads):
    source = FakeSource()
    store = await store_with(ORPHAN_IRI, UNKNOWN_IRI, OTHER_EXTERNAL_IRI)
    source.available_reads = reads
    summary, _ = await full_pass(source, store)
    assert summary.stopped and not summary.succeeded
    assert {ORPHAN_IRI, UNKNOWN_IRI, OTHER_EXTERNAL_IRI} <= await store.list_graphs()


async def test_source_lost_while_removing_leftovers(monkeypatch):
    source, store = FakeSource(), await store_with(ORPHAN_IRI)

    async def refuse(_public_id):
        raise SourceError("Several structures")

    monkeypatch.setattr(source, "find_uid", refuse)
    summary, _ = await full_pass(source, store)
    assert summary.entities["structure"].failed == 1 and summary.stopped is None
    assert await store.has_graph(ORPHAN_IRI)


@pytest.mark.parametrize("error, stops", [
    (StoreUnavailableError("lost"), True), (StoreError("refused"), False)
])
async def test_store_that_refuses_a_deletion(monkeypatch, error, stops):
    store = await store_with(ORPHAN_IRI)

    async def refuse(_iri):
        raise error

    # MemoryStore uses delete_graph to replace a graph: refuse the orphan only
    delete = store.delete_graph
    monkeypatch.setattr(
        store, "delete_graph", lambda iri: refuse(iri) if iri == ORPHAN_IRI else delete(iri)
    )
    summary, _ = await full_pass(store=store)
    assert not summary.succeeded and summary.deleted == 0
    assert bool(summary.stopped) is stops


async def test_empty_source():
    store = await store_with(LAB_IRI, UNKNOWN_IRI)
    summary, _ = await full_pass(FakeSource({}), store)
    assert summary.stopped and not summary.succeeded
    assert store.writes == []


async def test_empty_source_and_empty_store():
    summary, _ = await full_pass(FakeSource({}))
    assert summary.succeeded


async def test_lost_deletion():
    source, store = FakeSource(), RecordingStore()
    await full_pass(source, store)
    del source.entities[TEAM]
    summary, lines = await full_pass(source, store)
    assert summary.succeeded and summary.deleted == 1
    assert len(await store.list_graphs()) == 6
    assert "no such structure in the source" in "".join(lines)


async def test_replaced_public_id():
    source, store = FakeSource(), RecordingStore()
    await full_pass(source, store)
    source.change(TEAM, public_id=ORPHAN_ID)
    summary, _ = await full_pass(source, store)
    graphs = await store.list_graphs()
    assert summary.deleted == 1 and len(graphs) == 7
    assert ORPHAN_IRI in graphs
    assert f"{BASE}/structure/66666666-6666-4666-8666-666666666666" not in graphs


async def test_structure_created_during_the_pass(monkeypatch):
    source, store = FakeSource(), await store_with(ORPHAN_IRI)
    before = await source.list_uids()
    source.entities["local-NEW"] = structure(uid="local-NEW", public_id=ORPHAN_ID)

    async def list_before():
        return before

    monkeypatch.setattr(source, "list_uids", list_before)
    summary, _ = await full_pass(source, store)
    assert summary.succeeded and summary.deleted == 0
    assert summary.entities["structure"].published == 7
    assert ("replace", ORPHAN_IRI) in store.writes


async def test_last_reference_removed():
    source, store = FakeSource(), RecordingStore()
    await full_pass(source, store)
    source.change(LAB, member_of=[])
    summary, _ = await full_pass(source, store)
    assert summary.deleted == 1 and not await store.has_graph(EXTERNAL_IRI)


async def test_shared_objects_that_refer_to_each_other():
    store = await store_with()
    third = f"{BASE}/external-structure/ror-3"
    await store.replace_graph(OTHER_EXTERNAL_IRI, graph_of(OTHER_EXTERNAL_IRI, third))
    await store.replace_graph(third, graph_of(third, OTHER_EXTERNAL_IRI))
    summary, _ = await full_pass(store=store)
    assert summary.deleted == 2
    assert not await store.has_graph(OTHER_EXTERNAL_IRI) and not await store.has_graph(third)


async def test_shared_object_kept_through_another():
    source, store = FakeSource(), RecordingStore()
    source.entities["ror-2"] = structure(uid="ror-2", public_id=None, external=True)
    source.change(EXTERNAL_UID, part_of=[link(source, "ror-2")])
    for _ in range(2):
        summary, _ = await full_pass(source, store)
        assert summary.succeeded and summary.deleted == 0
        assert await store.has_graph(OTHER_EXTERNAL_IRI)


async def test_graph_written_with_another_base(logs):
    store = await store_with(UNKNOWN_IRI)
    summary, _ = await full_pass(store=store)
    assert summary.succeeded and summary.deleted == 1
    assert not await store.has_graph(UNKNOWN_IRI)
    # Those of rdflib, about the store in memory, have a `logger`
    [warning] = [
        line for line in logs() if line["level"] == "WARNING" and "logger" not in line
    ]
    assert warning["graph"] == UNKNOWN_IRI


async def test_graph_of_a_type_that_is_not_synced(logs):
    store = await store_with(PERSON_IRI)
    summary, lines = await full_pass(store=store)
    assert summary.succeeded and summary.deleted == 1
    assert not await store.has_graph(PERSON_IRI)
    assert f"delete {PERSON_IRI}: not of a type that this service syncs" in lines
    assert [line["graph"] for line in logs() if line["level"] == "WARNING" and "graph" in line] == [
        PERSON_IRI
    ]
    assert set(summary.entities) == {"structure", "external-structure"}


@pytest.mark.parametrize("iri, entity_type", [
    (UNKNOWN_IRI, "unknown"), (PERSON_IRI, "person"),
    (OTHER_EXTERNAL_IRI, "external-structure"),
])
async def test_refused_deletion_is_counted_for_its_own_type(monkeypatch, iri, entity_type):
    store = await store_with(iri)
    delete = store.delete_graph

    async def refuse(target):
        if target == iri:
            raise StoreError("refused")
        await delete(target)

    monkeypatch.setattr(store, "delete_graph", refuse)
    summary, lines = await full_pass(store=store)
    assert not summary.succeeded and summary.entities[entity_type].failed == 1
    assert summary.entities["structure"].failed == 0
    assert f"fail {entity_type} {iri}: refused" in lines


async def test_counts_per_condition(logs):
    source = FakeSource()
    source.change(TEAM, types=["OrganizationUnit"])
    summary, lines = await full_pass(source, module="without_support_units")
    counts = summary.entities["structure"]
    assert counts.published == 4 and counts.refused == {"STRUCT-01": 1, "P1-STRUCT-10": 1}
    # A refusal is not a failure
    assert summary.succeeded
    assert f"refuse structure {TEAM} (unchanged) STRUCT-01" in lines
    last = logs()[-1]
    assert last["completed"] is True and last["deleted"] == 0
    assert last["entities"]["structure"] == {
        "published": 4, "refused": {"STRUCT-01": 1, "P1-STRUCT-10": 1}, "failed": 0
    }


class LeakingStore(RecordingStore):
    """Adds a dead link to a graph after it is written"""

    async def find_forbidden(self, base_iri):
        await self.replace_graph(LAB_IRI, graph_of(LAB_IRI, ORPHAN_IRI))
        return await super().find_forbidden(base_iri)


async def test_forbidden_data_makes_the_pass_fail(logs):
    summary, _ = await full_pass(store=LeakingStore())
    assert summary.violations == (Violation(queries.DEAD_LINK, LAB_IRI),)
    assert summary.stopped is None and not summary.succeeded
    [line] = [line for line in logs() if line.get("check")]
    assert (line["check"], line["graph"]) == (queries.DEAD_LINK, LAB_IRI)


async def test_outdated_store_ends_like_an_empty_one():
    """Also checks that a dry run announces what the real pass does"""
    source = FakeSource()
    outdated = MemoryStore()
    await full_pass(source, outdated)
    # Missing, outdated and orphan graphs, and structures that leave publication
    await outdated.delete_graph(f"{BASE}/structure/11111111-1111-4111-8111-111111111111")
    await outdated.replace_graph(LAB_IRI, graph_of(LAB_IRI, ORPHAN_IRI, name="Ancien"))
    for iri in (ORPHAN_IRI, UNKNOWN_IRI, OTHER_EXTERNAL_IRI):
        await outdated.replace_graph(iri, graph_of(iri))
    source.change(LAB, member_of=[link(source, UNIV), link(source, SUPPORT)])
    before = await outdated.list_graphs()

    dry_run = DryRunStore(outdated)
    announced, dry_lines = await full_pass(source, dry_run, "without_support_units", True)
    assert await outdated.list_graphs() == before
    done, real_lines = await full_pass(source, outdated, "without_support_units")
    assert dry_lines == real_lines
    assert announced == done and done.succeeded

    # What was announced is what happened to the store
    after = await outdated.list_graphs()
    deleted = {line.split()[1].rstrip(":") for line in dry_lines if line.startswith("delete")}
    written = {line.split()[1] for line in dry_lines if line.startswith("write")}
    assert deleted == before - after and len(deleted) == done.deleted == 5
    assert written == after

    fresh = MemoryStore()
    await full_pass(source, fresh, "without_support_units")
    assert after == await fresh.list_graphs()
    for iri in after:
        kept, expected = (graph(pipeline(store=store), iri) for store in (outdated, fresh))
        assert isomorphic(kept, expected)


async def test_change_of_base():
    source, store = FakeSource(), MemoryStore()
    await full_pass(source, store)
    sync = pipeline(source, store=store)
    moved = type(sync)({"structure": source}, store, engine(), PublicIris("https://new.example.org"), sync.today)
    summary = await FullPass(moved).run()
    assert summary.succeeded and summary.deleted == 7
    assert {iri.split("/")[2] for iri in await store.list_graphs()} == {"new.example.org"}
