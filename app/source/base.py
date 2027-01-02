"""
Reading of the knowledge graph, which is never written to.
"""
from abc import ABC, abstractmethod
from typing import Dict, Iterable, Optional, Tuple

from app.models.source.base import EntityIdentity


class SourceError(Exception):
    """The source answered, but not with usable data. Never a reason to delete anything."""


class SourceUnavailableError(SourceError):
    """The source cannot be reached or refuses to answer: the next reads would fail too."""


class EntitySource(ABC):
    """The entities of one type in the knowledge graph."""

    @abstractmethod
    async def list_uids(self) -> Tuple[str, ...]:
        """List the `uid`s of all the internal entities."""

    @abstractmethod
    async def read(self, uids: Iterable[str]) -> Dict[str, EntityIdentity]:
        """
        Read entities in full, internal or external

        :param uids: their `uid`s
        :return: the entities by `uid`, without those that do not exist
        """

    @abstractmethod
    async def find_uid(self, public_id: str) -> Optional[str]:
        """
        Find the internal entity that has a public identifier

        :param public_id: the public identifier
        :return: the `uid` of the entity, or None if there is none
        """

    @abstractmethod
    async def find_referrers(self, entity_type: str, uid: str) -> Tuple[EntityIdentity, ...]:
        """
        Find the entities of this source that have a link to another entity, of any type.
        External ones are included only if they may have a graph.

        :param entity_type: type of the entity at the other end of the links
        :param uid: its `uid`
        :return: the entities, each given once; none for a type that they never point to
        """
