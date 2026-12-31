import json

import httpx
import pytest
from pydantic import SecretStr

from app.source.base import SourceError, SourceUnavailableError
from app.source.graphql_client import GraphQLClient

URL = "http://source.invalid/graphql"
STACK = {
    "message": "Failed about SECRET", "path": ["organizationUnits"],
    "extensions": {"code": "INTERNAL_SERVER_ERROR", "stacktrace": ["Error: SECRET", "at x.js"]},
}


def simulated(answer, key=None):
    """Build a client whose server is a function, and the list of the requests it gets"""
    requests = []

    def handle(request):
        requests.append(request)
        if isinstance(answer, Exception):
            raise answer
        return answer

    client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    return GraphQLClient(client, URL, key), requests


@pytest.mark.parametrize("key, header", [(SecretStr("KEY"), "KEY"), (None, None)])
async def test_request(key, header):
    client, requests = simulated(httpx.Response(200, json={"data": {"a": 1}}), key)
    assert await client.query("query Q { a }", {"b": 2}) == {"a": 1}
    [request] = requests
    assert (request.method, str(request.url)) == ("POST", URL)
    assert request.headers.get("x-api-key") == header
    assert json.loads(request.content) == {"query": "query Q { a }", "variables": {"b": 2}}


@pytest.mark.parametrize("answer", [
    httpx.ConnectError("SECRET"), httpx.ReadTimeout("SECRET"),
    httpx.Response(401), httpx.Response(500, json={"errors": [STACK]}),
    httpx.Response(302, headers={"Location": "http://other.invalid"}),
    httpx.Response(200, text="<html>SECRET"),
])
async def test_unreachable_or_refused(answer):
    client, _ = simulated(answer, SecretStr("SECRET"))
    with pytest.raises(SourceUnavailableError) as caught:
        await client.query("query Q { a }", {})
    assert "SECRET" not in str(caught.value)


@pytest.mark.parametrize("answer", [
    {"errors": [STACK]},
    {"data": None, "errors": [STACK]},
    {"data": {"organizationUnits": []}, "errors": [STACK]},
    {"data": {}, "errors": ["SECRET"]},
    {"data": {}, "errors": "SECRET"},
    {"data": None},
    [],
])
async def test_error_in_the_answer(answer):
    client, _ = simulated(httpx.Response(200, json=answer))
    with pytest.raises(SourceError) as caught:
        await client.query("query Q { a }", {})
    assert not isinstance(caught.value, SourceUnavailableError)
    assert "SECRET" not in str(caught.value) and "x.js" not in str(caught.value)


async def test_code_of_the_error_is_given():
    client, _ = simulated(httpx.Response(200, json={"errors": [STACK, STACK]}))
    with pytest.raises(SourceError, match="errors: INTERNAL_SERVER_ERROR$"):
        await client.query("query Q { a }", {})
