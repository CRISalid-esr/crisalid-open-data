"""
Reading of the knowledge graph, which is never written to.
"""
from abc import ABC, abstractmethod
from typing import Dict, Iterable, Optional, Tuple

from app.models.source.structure import StructureIdentity, StructureSource


class SourceError(Exception):
    """The source answered, but not with usable data. Never a reason to delete anything."""


class SourceUnavailableError(SourceError):
    """The source cannot be reached or refuses to answer: the next reads would fail too."""


class StructuresSource(ABC):
    """The structures of the knowledge graph."""

    @abstractmethod
    async def list_uids(self) -> Tuple[str, ...]:
        """List the `uid`s of all the internal structures."""

    @abstractmethod
    async def read(self, uids: Iterable[str]) -> Dict[str, StructureSource]:
        """
        Read structures in full, internal or external

        :param uids: their `uid`s
        :return: the structures by `uid`, without those that do not exist
        """

    @abstractmethod
    async def find_uid(self, public_id: str) -> Optional[str]:
        """
        Find the internal structure that has a public identifier

        :param public_id: the public identifier
        :return: the `uid` of the structure, or None if there is none
        """

    @abstractmethod
    async def find_referrers(self, uid: str) -> Tuple[StructureIdentity, ...]:
        """
        Find the structures, internal or external, that have a link to another

        :param uid: `uid` of the structure at the other end of the links
        :return: the structures, each given once
        """
