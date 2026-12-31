from typing import Any, Dict, Optional

import httpx
from pydantic import SecretStr

from app.source.base import SourceError, SourceUnavailableError


class GraphQLClient:
    """Sends queries to the GraphQL API."""

    def __init__(self, client: httpx.AsyncClient, url: str, api_key: Optional[SecretStr] = None):
        self._client = client
        self._url = url
        self._api_key = api_key

    async def query(self, query: str, variables: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run a query

        :param query: the GraphQL query
        :param variables: its variables
        :return: the data, only if the answer is complete
        :raises SourceUnavailableError: if the server cannot be reached or refuses the request
        :raises SourceError: if the answer holds an error, even with partial data
        """
        headers = {"x-api-key": self._api_key.get_secret_value()} if self._api_key else {}
        try:
            response = await self._client.post(
                self._url, json={"query": query, "variables": variables}, headers=headers
            )
        except httpx.HTTPError as error:
            raise SourceUnavailableError(
                f"The GraphQL API cannot be reached: {type(error).__name__}"
            ) from error
        if not response.is_success:
            # Apollo also answers this way when the key is refused
            raise SourceUnavailableError(
                f"The GraphQL API refused the request with status {response.status_code}"
            )
        try:
            answer = response.json()
        except ValueError as error:
            raise SourceUnavailableError("The GraphQL API did not answer in JSON") from error
        if not isinstance(answer, dict):
            raise SourceError("The GraphQL API did not give a GraphQL answer")
        if answer.get("errors"):
            raise SourceError(f"The GraphQL API reported errors: {_codes(answer['errors'])}")
        if not isinstance(answer.get("data"), dict):
            raise SourceError("The GraphQL API gave no data")
        return answer["data"]


def _codes(errors: Any) -> str:
    """
    Keep the codes only: messages may repeat data, and Apollo adds stack traces. The whole
    errors are in the logs of the API.
    """
    codes = set()
    for error in errors if isinstance(errors, list) else ():
        extensions = error.get("extensions") if isinstance(error, dict) else None
        code = extensions.get("code") if isinstance(extensions, dict) else None
        codes.add(code if isinstance(code, str) else "no code")
    return ", ".join(sorted(codes)) or "no code"
