from typing import Any, Dict, List, Optional, Tuple

from app.models.public.base import STRUCTURE_KINDS
from app.models.source.person import PersonIdentity, PersonSource
from app.source.graphql_source import GraphQLSource, links

# Most people are external, and are of no use here. A missing value means internal.
_INTERNAL = "OR: [{ external_EQ: false }, { external_EQ: null }]"

_LIST = f"""
query ListPeople($limit: Int!, $offset: Int!) {{
  people(
    where: {{ {_INTERNAL} }}
    limit: $limit, offset: $offset, sort: [{{ uid: ASC }}]
  ) {{ uid external }}
}}
"""

_FIND = """
query FindPerson($public_id: ID!) {
  people(where: { public_id_EQ: $public_id }) { uid external }
}
"""

_FIND_REFERRERS = f"""
query FindPeopleOfStructure($uid: ID!, $limit: Int!, $offset: Int!) {{
  people(
    where: {{ AND: [
      {{ {_INTERNAL} }}
      {{ OR: [
        {{ memberships_SOME: {{ uid_EQ: $uid }} }}
        {{ employments_SOME: {{ uid_EQ: $uid }} }}
        {{ responsibilities_SOME: {{ organization_SOME: {{ uid_EQ: $uid }} }} }}
      ] }}
    ] }}
    limit: $limit, offset: $offset, sort: [{{ uid: ASC }}]
  ) {{ uid external }}
}}
"""

_READ = """
query ReadPeople($uids: [ID!]!) {
  people(where: { uid_IN: $uids }) {
    uid public_id external display_name has_documents
    names { first_names { language value } last_names { language value } }
    identifiers { type value }
    membershipsConnection {
      edges { node { uid public_id external types } properties { start_date end_date } }
    }
    employmentsConnection {
      edges {
        node { uid public_id external types }
        properties { position_code start_date end_date }
      }
    }
    responsibilities {
      start_date end_date
      labels { language value }
      organization { uid public_id external types }
      position { generic_code labels { language value } }
    }
  }
}
"""


class GraphQLPeople(GraphQLSource):
    """The people, read through the GraphQL API. External ones are never listed."""
    name, plural, root = "person", "people", "people"
    identity_model, full_model = PersonIdentity, PersonSource
    list_query, read_query, find_query = _LIST, _READ, _FIND

    async def find_referrers(self, entity_type: str, uid: str) -> Tuple[PersonIdentity, ...]:
        if entity_type not in STRUCTURE_KINDS:
            return ()
        found = await self._pages(_FIND_REFERRERS, uid=uid)
        return tuple(person for person in found if not person.external)

    @staticmethod
    def _arrange(row: Dict[str, Any]) -> Dict[str, Any]:
        return row | {
            "memberships": links(row["membershipsConnection"]),
            "employments": links(row["employmentsConnection"]),
            "responsibilities": [
                item | {
                    "target": _only(item["organization"]), "position": _only(item["position"]),
                }
                for item in row["responsibilities"]
            ],
        }


def _only(items: List[Any]) -> Optional[Any]:
    """
    Get the single item of a list. Nothing tells which of several is right: the model then
    refuses the missing value, as it does when there is none.
    """
    return items[0] if len(items) == 1 else None
