import os

import httpx
import pytest

from app.store.http import HttpStore
from app.store.memory import MemoryStore


@pytest.fixture(name="store")
async def _store():
    """
    An empty store: in memory, or the real one at STORE_UNDER_TEST. A real store must be
    empty, and is emptied afterwards: never use one that holds anything of value.
    """
    address = os.environ.get("STORE_UNDER_TEST")
    if not address:
        yield MemoryStore()
        return
    async with httpx.AsyncClient() as client:
        store = HttpStore(client, f"{address}/query", f"{address}/store")
        if await store.list_graphs():
            pytest.fail("The store under test must be empty")
        try:
            yield store
        finally:
            for iri in await store.list_graphs():
                await store.delete_graph(iri)
