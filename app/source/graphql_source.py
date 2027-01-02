"""
What the sources of all entity types share when they read the GraphQL API.
"""
from abc import abstractmethod
from typing import Any, Dict, Iterable, List, Optional, Tuple, Type

from pydantic import ValidationError

from app.models.errors import describe_validation_error
from app.models.source.base import EntityIdentity
from app.source.base import EntitySource, SourceError
from app.source.graphql_client import GraphQLClient

_PAGE_SIZE = 500


class GraphQLSource(EntitySource):
    """
    Reads the entities of one type. Each implementation gives its models, its queries, and
    the reading of its rows:

    - `name`, `plural`: what its entities are called in the errors;
    - `root`: the field that all its queries ask for;
    - `list_query`: a page of entities, external ones being left out if there are any;
    - `read_query`: entities in full, by `$uids`;
    - `find_query`: the entities that have a `$public_id`.
    """
    name: str
    plural: str
    root: str
    identity_model: Type[EntityIdentity]
    full_model: Type[EntityIdentity]
    list_query: str
    read_query: str
    find_query: str

    def __init__(self, client: GraphQLClient, page_size: int = _PAGE_SIZE):
        self._client = client
        self._page_size = page_size

    @staticmethod
    @abstractmethod
    def _arrange(row: Dict[str, Any]) -> Dict[str, Any]:
        """Give a full row the shape of the model. A missing key is an invalid answer."""

    async def list_uids(self) -> Tuple[str, ...]:
        return tuple(
            item.uid for item in await self._pages(self.list_query) if not item.external
        )

    async def read(self, uids: Iterable[str]) -> Dict[str, EntityIdentity]:
        entities = map(self._full, await self._rows(self.read_query, uids=list(uids)))
        return {entity.uid: entity for entity in entities}

    async def find_uid(self, public_id: str) -> Optional[str]:
        found = map(self._identity, await self._rows(self.find_query, public_id=public_id))
        uids = [entity.uid for entity in found if not entity.external]
        if len(uids) > 1:
            raise SourceError(f"Several {self.plural} have the public_id {public_id}")
        return uids[0] if uids else None

    async def _pages(self, query: str, **variables: Any) -> Tuple[EntityIdentity, ...]:
        """Read all the pages of a list, in order."""
        found: Dict[str, EntityIdentity] = {}  # pages may overlap if the source changes
        offset = 0
        # Until an empty page: a short one may only mean that the server limits their size
        while rows := await self._rows(
                query, limit=self._page_size, offset=offset, **variables
        ):
            offset += len(rows)
            found.update((item.uid, item) for item in map(self._identity, rows))
        return tuple(found.values())

    async def _rows(self, query: str, **variables: Any) -> List[Any]:
        rows = (await self._client.query(query, variables)).get(self.root)
        if not isinstance(rows, list):
            raise SourceError(f"The GraphQL API gave no list of {self.plural}")
        return rows

    def _identity(self, row: Any) -> EntityIdentity:
        try:
            return self.identity_model.model_validate(row)
        except ValidationError as error:
            raise self._invalid(row, describe_validation_error(error)) from None

    def _full(self, row: Any) -> EntityIdentity:
        try:
            return self.full_model.model_validate(self._arrange(row))
        except ValidationError as error:
            raise self._invalid(row, describe_validation_error(error)) from None
        except (KeyError, TypeError) as error:
            raise self._invalid(row, type(error).__name__) from None

    def _invalid(self, row: Any, description: str) -> SourceError:
        """The original error is not chained, since it holds the invalid values."""
        uid = row.get("uid") if isinstance(row, dict) else None
        return SourceError(f"Invalid data for {self.name} {uid}: {description}")


def links(connection: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Bring the target of each link and its properties together."""
    return [edge["properties"] | {"target": edge["node"]} for edge in connection["edges"]]
