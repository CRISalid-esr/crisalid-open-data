"""
Stand-ins for the services at the edges
"""
from app.source.base import EntitySource, SourceError, SourceUnavailableError
from tests.helpers import institution, people


class FakeSource(EntitySource):
    """
    A source in memory, holding the synthetic institution by default. Tests change
    `entities`, and make reads fail with `failing` (uids) or `available_reads`.
    """

    LINKS = ("part_of", "member_of")

    def __init__(self, entities=None):
        self.entities = dict(self.default() if entities is None else entities)
        self.failing = set()
        self.available_reads = None  # number of reads before the source is lost
        self.reads = []
        self.referrer_reads = []

    @staticmethod
    def default():
        """The synthetic entities"""
        return institution()

    async def list_uids(self):
        return tuple(sorted(uid for uid, item in self.entities.items() if not item.external))

    async def read(self, uids):
        uids = list(uids)
        if self.available_reads is not None and len(self.reads) >= self.available_reads:
            raise SourceUnavailableError("The source is lost")
        self.reads.append(uids)
        if self.failing.intersection(uids):
            raise SourceError("Invalid data")
        return {uid: self.entities[uid] for uid in uids if uid in self.entities}

    async def find_uid(self, public_id):
        return next((
            uid for uid, item in self.entities.items()
            if item.public_id == public_id and not item.external
        ), None)

    async def find_referrers(self, entity_type, uid):
        if entity_type not in ("structure", "external-structure"):
            return ()
        self.referrer_reads.append(uid)
        return tuple(
            item for item in self.entities.values()
            if uid in {link.target.uid for name in self.LINKS for link in getattr(item, name)}
        )

    def change(self, uid, **fields):
        """Replace fields of an entity"""
        data = self.entities[uid].model_dump() | fields
        self.entities[uid] = type(self.entities[uid]).model_validate(data)


class FakePeople(FakeSource):
    """The same for people, holding those of the synthetic institution by default"""
    LINKS = ("memberships", "employments", "responsibilities")

    @staticmethod
    def default():
        return people()

    async def find_referrers(self, entity_type, uid):
        found = await super().find_referrers(entity_type, uid)
        return tuple(item for item in found if not item.external)
