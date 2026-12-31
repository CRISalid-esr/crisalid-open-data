import pytest
from rdflib import Dataset

from app.store.base import RdfStore
from app.store.dry_run import DryRunStore
from app.store.memory import MemoryStore
from tests.test_store.test_store import ENCODED, PARENT, UNIT, graph_of


class ReadOnlyStore(MemoryStore):
    """A store that refuses writes, once closed"""
    closed = False

    async def replace_graph(self, iri, graph):
        assert not self.closed
        await super().replace_graph(iri, graph)

    async def delete_graph(self, iri):
        assert not self.closed
        await super().delete_graph(iri)


@pytest.fixture(name="real")
async def _real():
    store = ReadOnlyStore()
    await store.replace_graph(UNIT, graph_of(UNIT, ENCODED))
    await store.replace_graph(ENCODED, graph_of(ENCODED))
    store.closed = True
    return store


async def state(store: RdfStore):
    """Read everything that the interface tells about the three addresses"""
    return (
        await store.list_graphs(),
        [await store.has_graph(iri) for iri in (UNIT, PARENT, ENCODED)],
        [await store.graphs_mentioning(iri) for iri in (UNIT, PARENT, ENCODED)],
    )


async def test_nothing_simulated(real):
    assert await state(DryRunStore(real)) == await state(real)


async def test_reads_reflect_simulated_writes(real):
    before = await state(real)
    dry_run, expected = DryRunStore(real), MemoryStore()
    await expected.replace_graph(ENCODED, graph_of(ENCODED))
    for store in (dry_run, expected):
        await store.replace_graph(UNIT, graph_of(UNIT, PARENT))
        await store.replace_graph(PARENT, graph_of(PARENT, ENCODED))
    assert await state(dry_run) == await state(expected)
    await dry_run.delete_graph(ENCODED)
    await dry_run.delete_graph(PARENT)
    await expected.delete_graph(ENCODED)
    await expected.delete_graph(PARENT)
    assert await state(dry_run) == await state(expected)
    assert await state(real) == before


async def test_deleted_then_written_again(real):
    dry_run = DryRunStore(real)
    await dry_run.delete_graph(UNIT)
    assert await dry_run.graphs_mentioning(ENCODED) == frozenset()
    await dry_run.replace_graph(UNIT, graph_of(UNIT))
    assert await dry_run.has_graph(UNIT)
    assert await dry_run.graphs_mentioning(ENCODED) == frozenset()


async def test_triples_that_would_be_written(real):
    dry_run = DryRunStore(real)
    await dry_run.replace_graph(PARENT, graph_of(PARENT))
    written = Dataset()
    written.parse(data=dry_run.to_trig(), format="trig")
    assert {str(quad[3]) for quad in written.quads()} == {PARENT}
