import os
import socket
import subprocess
import sys
import threading
import time

import pytest


@pytest.fixture(name="serve")
def _serve():
    """Give a function that opens a port, and answers one request there if told what"""
    servers, threads = [], []

    def answer(server, response):
        client, _ = server.accept()
        with client:
            client.recv(4096)
            client.sendall(response)

    def start(response=None):
        server = socket.create_server(("127.0.0.1", 0))
        server.settimeout(5)
        servers.append(server)
        if response:
            threads.append(threading.Thread(target=answer, args=(server, response)))
            threads[-1].start()
        return server.getsockname()[1]

    yield start
    for thread in threads:
        thread.join()
    for server in servers:
        server.close()


def check(port, **variables):
    """Run the command as a container engine does, and give its status"""
    environment = {
        name: value for name, value in os.environ.items() if name != "HEALTH_PORT"
    } | variables
    if port is not None:
        environment["HEALTH_PORT"] = str(port)
    return subprocess.run(
        [sys.executable, "-m", "app.healthcheck"], env=environment, check=False, timeout=10,
    ).returncode


def response(status):
    """A minimal response"""
    return f"HTTP/1.1 {status} Any\r\nContent-Length: 0\r\n\r\n".encode()


@pytest.mark.parametrize("status, expected", [(200, 0), (503, 1), (404, 1)])
def test_answer(serve, status, expected):
    assert check(serve(response(status))) == expected


def test_not_http(serve):
    assert check(serve(b"nonsense\r\n\r\n")) == 1


def test_refused_connection():
    with socket.socket() as reserved:  # bound but not listening
        reserved.bind(("127.0.0.1", 0))
        assert check(reserved.getsockname()[1]) == 1


def test_no_answer(serve):
    start = time.monotonic()
    assert check(serve()) == 1
    assert time.monotonic() - start < 5


@pytest.mark.parametrize("port", [None, "", " ", "none", "99999"])
def test_no_valid_port(port):
    assert check(port) == 1


def test_proxy_variables_are_ignored(serve):
    proxy = "http://127.0.0.1:1"
    assert check(serve(response(200)), http_proxy=proxy, HTTP_PROXY=proxy, ALL_PROXY=proxy) == 0


def test_standard_library_only():
    code = (
        "import sys, app.healthcheck\n"
        "print({name.split('.')[0] for name in sys.modules}"
        " - set(sys.stdlib_module_names) - {'app', '__main__'})"
    )
    result = subprocess.run(
        [sys.executable, "-S", "-c", code], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "set()"
