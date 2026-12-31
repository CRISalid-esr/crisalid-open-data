"""
Stand-ins for the services at the edges
"""
from app.source.base import SourceError, SourceUnavailableError, StructuresSource
from tests.helpers import institution


class FakeSource(StructuresSource):
    """
    A source in memory, holding the synthetic institution by default. Tests change
    `structures`, and make reads fail with `failing` (uids) or `available_reads`.
    """

    def __init__(self, structures=None):
        self.structures = dict(institution() if structures is None else structures)
        self.failing = set()
        self.available_reads = None  # number of reads before the source is lost
        self.reads = []
        self.referrer_reads = []

    async def list_uids(self):
        return tuple(sorted(uid for uid, item in self.structures.items() if not item.external))

    async def read(self, uids):
        uids = list(uids)
        if self.available_reads is not None and len(self.reads) >= self.available_reads:
            raise SourceUnavailableError("The source is lost")
        self.reads.append(uids)
        if self.failing.intersection(uids):
            raise SourceError("Invalid data")
        return {uid: self.structures[uid] for uid in uids if uid in self.structures}

    async def find_uid(self, public_id):
        return next((
            uid for uid, item in self.structures.items()
            if item.public_id == public_id and not item.external
        ), None)

    async def find_referrers(self, uid):
        self.referrer_reads.append(uid)
        return tuple(
            item for item in self.structures.values()
            if uid in {link.target.uid for link in (*item.part_of, *item.member_of)}
        )

    def change(self, uid, **fields):
        """Replace fields of a structure"""
        data = self.structures[uid].model_dump() | fields
        self.structures[uid] = type(self.structures[uid]).model_validate(data)
