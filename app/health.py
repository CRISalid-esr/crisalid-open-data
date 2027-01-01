"""
Health endpoint of the listener. It knows nothing about what makes it healthy.
"""
import asyncio
from contextlib import asynccontextmanager
from http import HTTPStatus
from typing import AsyncIterator, Awaitable, Callable, Optional

_REQUEST_SECONDS = 2

_BODIES = {
    HTTPStatus.OK: "healthy",
    HTTPStatus.SERVICE_UNAVAILABLE: "unhealthy",
    HTTPStatus.NOT_FOUND: "unknown",
}


class HealthPortError(Exception):
    """The health port cannot be opened."""


@asynccontextmanager
async def serve_health(
        port: Optional[int], is_healthy: Callable[[], Awaitable[bool]]
) -> AsyncIterator[None]:
    """
    Answer `GET /health` on all interfaces, with status 200 or 503, inside the context.
    It runs in the event loop of the caller, so that it stops answering if that is stuck.

    :param port: port to open, or None to do nothing
    :param is_healthy: gives the state of the moment
    :raises HealthPortError: if the port cannot be opened
    """
    if port is None:
        yield
        return

    async def answer(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            async with asyncio.timeout(_REQUEST_SECONDS):
                # Up to the end of the headers: closing with unread data would reset the
                # connection, and the client could lose the answer
                request = await reader.readuntil(b"\r\n\r\n")
            status = HTTPStatus.NOT_FOUND
            if request.split()[:2] == [b"GET", b"/health"]:
                healthy = await is_healthy()
                status = HTTPStatus.OK if healthy else HTTPStatus.SERVICE_UNAVAILABLE
            writer.write(_response(status))
            await writer.drain()
        except (OSError, EOFError, asyncio.LimitOverrunError):
            pass  # too slow, too long or gone: no answer
        finally:
            writer.close()

    try:
        server = await asyncio.start_server(answer, port=port)
    except OSError as error:
        raise HealthPortError(f"Cannot open the health port {port}: {error}") from error
    try:
        yield
    finally:
        # Without waiting for the requests in progress
        server.close()
        server.abort_clients()


def _response(status: HTTPStatus) -> bytes:
    body = _BODIES[status]
    return (
        f"HTTP/1.1 {status.value} {status.phrase}\r\n"
        "Content-Type: text/plain\r\n"
        f"Content-Length: {len(body)}\r\n"
        "Connection: close\r\n"
        "\r\n"
        f"{body}"
    ).encode("ascii")
