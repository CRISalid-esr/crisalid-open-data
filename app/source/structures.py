from typing import Any, Dict, Tuple

from app.models.public.base import STRUCTURE_KINDS
from app.models.source.structure import StructureIdentity, StructureSource
from app.source.graphql_source import GraphQLSource, links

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


class GraphQLStructures(GraphQLSource):
    """The structures, read through the GraphQL API."""
    name, plural, root = "structure", "structures", "organizationUnits"
    identity_model, full_model = StructureIdentity, StructureSource
    list_query, read_query, find_query = _LIST, _READ, _FIND

    async def find_referrers(self, entity_type: str, uid: str) -> Tuple[StructureIdentity, ...]:
        if entity_type not in STRUCTURE_KINDS:
            return ()
        return await self._pages(_FIND_REFERRERS, uid=uid)

    @staticmethod
    def _arrange(row: Dict[str, Any]) -> Dict[str, Any]:
        return row | {
            "part_of": links(row["part_ofConnection"]),
            "member_of": links(row["member_ofConnection"]),
        }
