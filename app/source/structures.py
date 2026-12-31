from typing import Any, Dict, Iterable, List, Optional, Tuple

from pydantic import ValidationError

from app.models.errors import describe_validation_error
from app.models.source.structure import StructureIdentity, StructureSource
from app.source.base import SourceError, StructuresSource
from app.source.graphql_client import GraphQLClient

_PAGE_SIZE = 500

_LIST = """
query ListStructures($limit: Int!, $offset: Int!) {
  organizationUnits(limit: $limit, offset: $offset, sort: [{ uid: ASC }]) { uid external }
}
"""

_FIND = """
query FindStructure($public_id: ID!) {
  organizationUnits(where: { public_id_EQ: $public_id }) { uid external }
}
"""

_FIND_REFERRERS = """
query FindReferrers($uid: ID!, $limit: Int!, $offset: Int!) {
  organizationUnits(
    where: { OR: [{ part_of_SOME: { uid_EQ: $uid } }, { member_of_SOME: { uid_EQ: $uid } }] }
    limit: $limit, offset: $offset, sort: [{ uid: ASC }]
  ) { uid external }
}
"""

_READ = """
query ReadStructures($uids: [ID!]!) {
  organizationUnits(where: { uid_IN: $uids }) {
    uid public_id external types national_type
    long_labels { language value }
    short_labels { language value }
    descriptions { language value }
    identifiers { type value }
    part_ofConnection {
      edges { node { uid public_id external } properties { start_date end_date } }
    }
    member_ofConnection {
      edges { node { uid public_id external } properties { position start_date end_date } }
    }
  }
}
"""


class GraphQLStructures(StructuresSource):
    """The structures, read through the GraphQL API."""

    def __init__(self, client: GraphQLClient, page_size: int = _PAGE_SIZE):
        self._client = client
        self._page_size = page_size

    async def list_uids(self) -> Tuple[str, ...]:
        return tuple(item.uid for item in await self._pages(_LIST) if not item.external)

    async def read(self, uids: Iterable[str]) -> Dict[str, StructureSource]:
        structures = map(_structure, await self._rows(_READ, uids=list(uids)))
        return {structure.uid: structure for structure in structures}

    async def find_uid(self, public_id: str) -> Optional[str]:
        found = map(_identity, await self._rows(_FIND, public_id=public_id))
        uids = [structure.uid for structure in found if not structure.external]
        if len(uids) > 1:
            raise SourceError(f"Several structures have the public_id {public_id}")
        return uids[0] if uids else None

    async def find_referrers(self, uid: str) -> Tuple[StructureIdentity, ...]:
        return await self._pages(_FIND_REFERRERS, uid=uid)

    async def _pages(self, query: str, **variables: Any) -> Tuple[StructureIdentity, ...]:
        """Read all the pages of a list, in order."""
        found: Dict[str, StructureIdentity] = {}  # pages may overlap if the source changes
        offset = 0
        # Until an empty page: a short one may only mean that the server limits their size
        while rows := await self._rows(
                query, limit=self._page_size, offset=offset, **variables
        ):
            offset += len(rows)
            found.update((item.uid, item) for item in map(_identity, rows))
        return tuple(found.values())

    async def _rows(self, query: str, **variables: Any) -> List[Any]:
        rows = (await self._client.query(query, variables)).get("organizationUnits")
        if not isinstance(rows, list):
            raise SourceError("The GraphQL API gave no list of structures")
        return rows


def _identity(row: Any) -> StructureIdentity:
    try:
        return StructureIdentity.model_validate(row)
    except ValidationError as error:
        raise _invalid(row, describe_validation_error(error)) from None


def _structure(row: Any) -> StructureSource:
    try:
        return StructureSource.model_validate(row | {
            "part_of": _links(row["part_ofConnection"]),
            "member_of": _links(row["member_ofConnection"]),
        })
    except ValidationError as error:
        raise _invalid(row, describe_validation_error(error)) from None
    except (KeyError, TypeError) as error:
        raise _invalid(row, type(error).__name__) from None


def _links(connection: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Bring the target of each link and its properties together."""
    return [edge["properties"] | {"target": edge["node"]} for edge in connection["edges"]]


def _invalid(row: Any, description: str) -> SourceError:
    """The original error is not chained, since it holds the invalid values."""
    uid = row.get("uid") if isinstance(row, dict) else None
    return SourceError(f"Invalid data for structure {uid}: {description}")
