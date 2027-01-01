import pytest

from app.messaging.handler import NeighboursError, SignalHandler
from app.messaging.signals import Action, Signal
from app.pipeline import InvalidPublicIdError
from app.source.base import SourceError, SourceUnavailableError
from app.store.base import StoreUnavailableError
from tests.fakes import FakeSource
from tests.helpers import PARENT_PUBLIC_ID
from tests.test_evaluation import EXTERNAL_UID, LAB, SUPPORT, TEAM, UNIV, link
from tests.test_impact import TEAM_IRI, UNIV_IRI, filled
from tests.test_pipeline import LAB_IRI, graph, pipeline

UNPUBLISHED = {"types": ["OrganizationUnit"]}


class Clock:
    """Records the waits, and may do something during each"""

    def __init__(self, *actions):
        self.waits = []
        self.actions = list(actions)

    async def sleep(self, seconds):
        """Wait, in no time"""
        self.waits.append(seconds)
        if self.actions:
            self.actions.pop(0)()


def updated(uid=LAB, action=Action.UPDATED, public_id=None):
    """Build a signal"""
    return Signal(entity_type="structure", action=action, uid=uid, public_id=public_id)


def mentions(sync, iri, target):
    """Tell whether a graph of the store mentions an IRI"""
    return target in graph(sync, iri).serialize(format="nt")



async def test_unchanged_reads_nothing():
    sync = pipeline()
    await SignalHandler(sync).handle(updated(action=Action.UNCHANGED), redelivered=True)
    assert sync.sources["structure"].reads == [] and sync.store.writes == []


@pytest.mark.parametrize("action", [Action.CREATED, Action.UPDATED, Action.DELETED])
async def test_current_state_is_published(action):
    source = FakeSource()
    sync = await filled(source)
    source.change(LAB, short_labels=[{"value": "NEWNAME", "language": "fr"}])
    for _ in range(2):
        await SignalHandler(sync).handle(updated(action=action, public_id=PARENT_PUBLIC_ID))
        assert mentions(sync, LAB_IRI, "NEWNAME")


async def test_parent_entering_publication():
    source = FakeSource()
    source.change(LAB, **UNPUBLISHED)
    sync = await filled(source)
    assert not mentions(sync, TEAM_IRI, LAB_IRI)
    source.structures[LAB] = FakeSource().structures[LAB]
    await SignalHandler(sync).handle(updated())
    assert mentions(sync, TEAM_IRI, LAB_IRI)


async def test_parent_leaving_publication():
    source = FakeSource()
    sync = await filled(source)
    source.change(LAB, **UNPUBLISHED)
    await SignalHandler(sync).handle(updated())
    assert not await sync.store.has_graph(LAB_IRI)
    assert await sync.store.graphs_mentioning(LAB_IRI) == frozenset()
    assert await sync.store.has_graph(TEAM_IRI)


@pytest.mark.parametrize("graph_left", [True, False])
async def test_structure_deleted(graph_left):
    source = FakeSource()
    sync = await filled(source)
    del source.structures[LAB]
    if not graph_left:  # an earlier attempt was interrupted after the deletion
        await sync.store.delete_graph(LAB_IRI)
    await SignalHandler(sync).handle(
        updated(action=Action.DELETED, public_id=PARENT_PUBLIC_ID)
    )
    assert not await sync.store.has_graph(LAB_IRI)
    assert await sync.store.graphs_mentioning(LAB_IRI) == frozenset()
    assert await sync.store.has_graph(TEAM_IRI)


@pytest.mark.parametrize("uid", ["unknown", EXTERNAL_UID])
async def test_missing_without_public_id(uid):
    sync = await filled(FakeSource())
    sync.store.writes.clear()
    await SignalHandler(sync).handle(updated(uid, Action.DELETED))
    assert sync.store.writes == []


async def test_missing_with_an_invalid_public_id():
    with pytest.raises(InvalidPublicIdError):
        await SignalHandler(pipeline()).handle(updated("unknown", public_id="unknown"))


async def test_chain_of_publications():
    source = FakeSource()
    # A condition of the module: every parent must be published
    source.change(LAB, member_of=[])
    source.structures["local-SUBTEAM"] = source.structures[TEAM].model_copy(update={
        "uid": "local-SUBTEAM", "public_id": "77777777-7777-4777-8777-777777777777",
    })
    source.change("local-SUBTEAM", part_of=[link(source, TEAM)])
    sync = pipeline(source, "looping")
    for uid in (LAB, TEAM, "local-SUBTEAM"):
        await sync.sync("structure", uid)
    assert len(await sync.store.list_graphs()) == 3
    source.change(LAB, **UNPUBLISHED)
    await SignalHandler(sync).handle(updated())
    assert await sync.store.list_graphs() == frozenset()


async def test_structures_pointing_to_each_other():
    source = FakeSource()
    source.structures = {uid: source.structures[uid] for uid in (LAB, TEAM)}
    source.change(LAB, member_of=[], part_of=[link(source, TEAM)])
    sync = pipeline(source)
    await SignalHandler(sync).handle(updated())
    assert mentions(sync, LAB_IRI, TEAM_IRI) and mentions(sync, TEAM_IRI, LAB_IRI)
    assert sync.store.writes == [("replace", LAB_IRI), ("replace", TEAM_IRI)]


async def test_decision_unchanged():
    sync = await filled(FakeSource())
    sync.store.writes.clear()
    await SignalHandler(sync).handle(updated())
    assert sync.sources["structure"].referrer_reads == []
    assert ("replace", TEAM_IRI) not in sync.store.writes


async def test_source_that_comes_back(logs):
    source = FakeSource()
    source.available_reads = 0
    clock = Clock(*[lambda: None] * 7, lambda: setattr(source, "available_reads", None))
    sync = pipeline(source)
    await SignalHandler(sync, clock.sleep).handle(updated())
    assert clock.waits == [1, 2, 4, 8, 16, 32, 60, 60]
    assert await sync.store.has_graph(LAB_IRI)
    errors = [line for line in logs() if line["level"] == "ERROR"]
    assert [line["retry_in"] for line in errors] == clock.waits
    assert {line["uid"] for line in errors} == {LAB}


async def test_store_that_comes_back():
    sync = pipeline()
    sync.store.refused = LAB_IRI
    clock = Clock(lambda: setattr(sync.store, "refused", None))
    await SignalHandler(sync, clock.sleep).handle(updated())
    assert clock.waits == [1]
    assert await sync.store.has_graph(LAB_IRI)


async def test_unreachable_source_deletes_nothing():
    class Stop(Exception):
        """Ends the retries"""

    def stop():
        raise Stop

    source = FakeSource()
    sync = await filled(source)
    before = await sync.store.list_graphs()
    source.available_reads = 0
    with pytest.raises(Stop):
        await SignalHandler(sync, Clock(stop).sleep).handle(
            updated(action=Action.DELETED, public_id=PARENT_PUBLIC_ID)
        )
    assert await sync.store.list_graphs() == before


async def test_interruption_before_the_neighbours():
    """The store is lost after the write of the lab, which only looks new once"""
    source = FakeSource()
    source.change(LAB, **UNPUBLISHED)
    sync = await filled(source)
    source.structures[LAB] = FakeSource().structures[LAB]
    sync.store.refused = TEAM_IRI
    clock = Clock(lambda: setattr(sync.store, "refused", None))
    await SignalHandler(sync, clock.sleep).handle(updated())
    assert clock.waits == [1]
    assert mentions(sync, TEAM_IRI, LAB_IRI)


async def test_message_redelivered_after_an_interruption():
    source = FakeSource()
    source.change(LAB, **UNPUBLISHED)
    sync = await filled(source)
    source.structures[LAB] = FakeSource().structures[LAB]
    await sync.sync("structure", LAB)  # then the process stops
    await SignalHandler(sync).handle(updated(), redelivered=True)
    assert mentions(sync, TEAM_IRI, LAB_IRI)


async def test_interruption_further_down_the_chain():
    """The team had changed as a result, but not those that point to it"""
    source = FakeSource()
    source.structures["local-SUBTEAM"] = source.structures[TEAM].model_copy(update={
        "uid": "local-SUBTEAM", "public_id": "77777777-7777-4777-8777-777777777777",
    })
    source.change("local-SUBTEAM", part_of=[link(source, TEAM)])
    sync = await filled(source)
    source.change(TEAM, **UNPUBLISHED)
    await sync.sync("structure", TEAM)
    await SignalHandler(sync).handle(updated(), redelivered=True)
    assert await sync.store.graphs_mentioning(TEAM_IRI) == frozenset()


@pytest.mark.parametrize("error", [SourceError("Invalid data"), RuntimeError("HIDDEN")])
async def test_failing_neighbour_does_not_prevent_the_others(logs, error):
    source = FakeSource()
    source.change(UNIV, **UNPUBLISHED)
    sync = await filled(source)
    source.structures[UNIV] = FakeSource().structures[UNIV]
    read = source.read

    async def failing_read(uids):
        uids = list(uids)
        if uids == [SUPPORT]:
            raise error
        return await read(uids)

    source.read = failing_read
    with pytest.raises(NeighboursError):
        await SignalHandler(sync).handle(updated(UNIV))
    assert mentions(sync, LAB_IRI, UNIV_IRI)
    [line] = [line for line in logs() if line["level"] == "ERROR"]
    assert line["uid"] == SUPPORT and "HIDDEN" not in str(line)


async def test_failure_of_the_structure_itself():
    source = FakeSource()
    sync = await filled(source)
    source.failing.add(LAB)
    clock = Clock()
    with pytest.raises(SourceError) as caught:
        await SignalHandler(sync, clock.sleep).handle(updated())
    assert not isinstance(caught.value, (SourceUnavailableError, StoreUnavailableError))
    assert clock.waits == [] and await sync.store.has_graph(LAB_IRI)
