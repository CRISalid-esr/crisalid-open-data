import asyncio
import socket

import pytest

from app import health
from app.health import HealthPortError, serve_health


@pytest.fixture(name="port")
def _port():
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        return reserved.getsockname()[1]


async def healthy():
    """A healthy state"""
    return True


async def unhealthy():
    """An unhealthy state"""
    return False


async def ask(port, request):
    """Send a request, and give the status line, the headers and the body"""
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write(request)
    async with asyncio.timeout(1):
        answer = (await reader.read()).decode()
    writer.close()
    head, _, content = answer.partition("\r\n\r\n")
    status, *headers = head.split("\r\n")
    return status, headers, content


@pytest.mark.parametrize("state, request_line, status, content", [
    (healthy, "GET /health HTTP/1.1", "HTTP/1.1 200 OK", "healthy"),
    (unhealthy, "GET /health HTTP/1.1", "HTTP/1.1 503 Service Unavailable", "unhealthy"),
    (healthy, "GET / HTTP/1.1", "HTTP/1.1 404 Not Found", "unknown"),
    (healthy, "GET /health/more HTTP/1.1", "HTTP/1.1 404 Not Found", "unknown"),
    (healthy, "POST /health HTTP/1.1", "HTTP/1.1 404 Not Found", "unknown"),
    (healthy, "", "HTTP/1.1 404 Not Found", "unknown"),
])
async def test_answer(port, state, request_line, status, content):
    async with serve_health(port, state):
        answer = await ask(port, f"{request_line}\r\nHost: localhost\r\n\r\n".encode())
    # Nothing but the state
    assert answer == (status, [
        "Content-Type: text/plain", f"Content-Length: {len(content)}", "Connection: close",
    ], content)


@pytest.mark.parametrize("request_bytes", [b"", b"GET /health HTTP/1.1\r\n", b"x" * 100_000])
async def test_incomplete_request_is_dropped(monkeypatch, port, request_bytes):
    monkeypatch.setattr(health, "_REQUEST_SECONDS", 0.05)
    async with serve_health(port, healthy):
        try:
            assert (await ask(port, request_bytes))[0] == ""
        except ConnectionResetError:
            pass  # closed with unread data
        assert (await ask(port, b"GET /health HTTP/1.1\r\n\r\n"))[2] == "healthy"


async def test_port_is_closed_at_the_end(port):
    async with serve_health(port, healthy):
        pass
    with pytest.raises(ConnectionRefusedError):
        await ask(port, b"")


async def test_port_already_used(port):
    with socket.create_server(("127.0.0.1", port)):
        with pytest.raises(HealthPortError, match=str(port)):
            async with serve_health(port, healthy):
                pass
