import asyncio
import json
import os
import signal
import socket
import time

import pytest
from rdflib import Dataset
from typer.testing import CliRunner

from app import cli
from app.config import get_app_settings
from tests.fakes import FakePeople, FakeSource
from tests.test_evaluation import LAB, TEAM
from tests.test_impact import AUTHOR, DOCTORAL
from tests.test_pipeline import EXTERNAL_IRI, LAB_IRI, RecordingStore


@pytest.fixture(autouse=True)
def _settings(monkeypatch):
    monkeypatch.setenv("APP_ENV", "TEST")
    get_app_settings.cache_clear()
    yield
    get_app_settings.cache_clear()


@pytest.fixture(name="services")
def _services(monkeypatch):
    source, store = FakeSource(), RecordingStore()
    monkeypatch.setattr(cli, "GraphQLStructures", lambda client: source)
    monkeypatch.setattr(cli, "GraphQLPeople", lambda client: FakePeople({}))
    monkeypatch.setattr(cli, "HttpStore", lambda client, query_url, graph_url: store)
    return source, store


def run(*arguments):
    """Run the command"""
    return CliRunner().invoke(cli.app, ["rebuild", *arguments])


def test_success(services):
    result = run()
    assert result.exit_code == 0
    lines = [json.loads(line) for line in result.stdout.splitlines()]
    assert lines[-1]["message"] == "Full pass ended"
    assert ("replace", LAB_IRI) in services[1].writes


def test_failure(services):
    services[0].failing.add(TEAM)
    result = run()
    assert result.exit_code == 1
    assert ("replace", LAB_IRI) in services[1].writes


def test_source_lost(services):
    services[0].available_reads = 0
    assert run().exit_code == 1


def test_dry_run(services):
    services[0].change(TEAM, types=["OrganizationUnit"])
    result = run("--dry-run")
    assert result.exit_code == 0
    assert services[1].writes == []
    lines = result.stdout.splitlines()
    assert f"publish structure {LAB} (entered)" in lines
    assert f"refuse structure {TEAM} (unchanged) STRUCT-01" in lines
    assert "structure: 1 refused by STRUCT-01" in lines
    # Logs go to standard error
    assert json.loads(result.stderr.splitlines()[-1])["message"] == "Full pass ended"


def test_dry_run_with_people(services, monkeypatch):
    monkeypatch.setattr(cli, "GraphQLPeople", lambda client: FakePeople())
    result = run("--dry-run")
    assert result.exit_code == 0 and services[1].writes == []
    lines = result.stdout.splitlines()
    assert f"publish person {AUTHOR} (entered)" in lines
    assert f"refuse person {DOCTORAL} (unchanged) PERS-01" in lines
    assert "structure: 6 published, 0 failed" in lines
    assert "person: 3 published, 0 failed" in lines
    assert "person: 1 refused by PERS-01" in lines
    assert list(json.loads(result.stderr.splitlines()[-1])["entities"]) == [
        "structure", "external-structure", "person"
    ]


def test_failed_dry_run(services):
    services[0].failing.add(TEAM)
    assert run("--dry-run").exit_code == 1


def test_triples(services):
    result = run("--dry-run", "--triples")
    assert result.exit_code == 0 and services[1].writes == []
    assert f"# publish structure {LAB} (entered)" in result.stdout
    dataset = Dataset()
    dataset.parse(data=result.stdout, format="trig")
    graphs = {str(quad[3]) for quad in dataset.quads()}
    assert len(graphs) == 7 and {LAB_IRI, EXTERNAL_IRI} <= graphs


def test_triples_without_dry_run(services):
    assert run("--triples").exit_code == 2
    assert services[1].writes == []


def test_invalid_configuration(services, monkeypatch):
    monkeypatch.setenv("GRAPHQL_URL", "invalid")
    monkeypatch.setenv("GRAPHQL_API_KEY", "SECRET")
    result = run()
    assert result.exit_code == 1
    assert "GRAPHQL_URL" in result.stdout and "SECRET" not in result.output
    assert services[1].writes == []


BROKER = {"AMQP_HOST": "127.0.0.1", "AMQP_USER": "reader", "AMQP_PASSWORD": "SECRET"}


@pytest.fixture(name="broker")
def _broker(services, monkeypatch):
    for name, value in BROKER.items():
        monkeypatch.setenv(name, value)
    return services


def run_listener():
    """Run the listener"""
    return CliRunner().invoke(cli.app, ["listen"])


@pytest.mark.parametrize("name", BROKER)
def test_missing_broker_setting(broker, monkeypatch, name):
    monkeypatch.delenv(name)
    result = run_listener()
    assert result.exit_code == 1
    [line] = [json.loads(line) for line in result.stdout.splitlines()]
    assert line["level"] == "ERROR" and line["message"].endswith(f"missing {name}")
    assert broker[0].reads == []


@pytest.mark.usefixtures("broker")
def test_unreachable_broker(monkeypatch):
    with socket.socket() as reserved:  # bound but not listening: connections are refused
        reserved.bind(("127.0.0.1", 0))
        monkeypatch.setenv("AMQP_PORT", str(reserved.getsockname()[1]))
        result = run_listener()
    assert result.exit_code == 1
    last = json.loads(result.stdout.splitlines()[-1])
    assert last["level"] == "ERROR" and "broker" in last["message"]
    assert "SECRET" not in result.output


@pytest.mark.usefixtures("broker")
@pytest.mark.parametrize("number", [signal.SIGTERM, signal.SIGINT])
@pytest.mark.parametrize("closing", [None, OSError("closing failed")])
def test_termination(monkeypatch, number, closing):
    async def follow(_settings, _handler, _probe):
        os.kill(os.getpid(), number)
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            if closing:
                raise closing from None
            raise

    monkeypatch.setattr(cli, "follow_events", follow)
    result = run_listener()
    assert result.exit_code == 0
    assert json.loads(result.stdout.splitlines()[-1])["message"] == "Listener stopped"


@pytest.mark.usefixtures("broker")
def test_termination_while_the_broker_does_not_answer(monkeypatch):
    async def follow(_settings, _handler, _probe):
        os.kill(os.getpid(), signal.SIGTERM)
        try:
            await asyncio.Event().wait()
        finally:
            try:
                await asyncio.Event().wait()  # closes the consumer
            finally:
                await asyncio.Event().wait()  # closes the connection

    monkeypatch.setattr(cli, "_CLOSING_SECONDS", 0.01)
    monkeypatch.setattr(cli, "follow_events", follow)
    assert run_listener().exit_code == 0


def test_rebuild_without_broker_settings(services, monkeypatch):
    for name in BROKER:
        monkeypatch.delenv(name, raising=False)
    assert run().exit_code == 0 and services[1].writes


@pytest.fixture(name="port")
def _port(monkeypatch):
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        port = reserved.getsockname()[1]
    monkeypatch.setenv("HEALTH_PORT", str(port))
    return port


@pytest.mark.usefixtures("broker")
def test_health_port_is_open_before_the_broker_is_reached(monkeypatch, port):
    answers = []

    async def follow(_settings, _handler, _probe):
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.write(b"GET /health HTTP/1.1\r\n\r\n")
        answers.append(await reader.read())
        writer.close()
        os.kill(os.getpid(), signal.SIGTERM)
        await asyncio.Event().wait()

    monkeypatch.setattr(cli, "follow_events", follow)
    assert run_listener().exit_code == 0
    assert answers[0].startswith(b"HTTP/1.1 503 ")


@pytest.mark.usefixtures("broker")
@pytest.mark.parametrize("value", [None, ""])
def test_no_health_port(monkeypatch, value):
    monkeypatch.delenv("HEALTH_PORT", raising=False)
    if value is not None:
        monkeypatch.setenv("HEALTH_PORT", value)

    async def start_server(*_arguments, **_options):
        raise AssertionError("a port was opened")

    async def follow(_settings, _handler, _probe):
        os.kill(os.getpid(), signal.SIGTERM)
        await asyncio.Event().wait()

    monkeypatch.setattr(asyncio, "start_server", start_server)
    monkeypatch.setattr(cli, "follow_events", follow)
    assert run_listener().exit_code == 0


@pytest.mark.usefixtures("broker")
def test_health_port_already_used(monkeypatch, port):
    async def follow(_settings, _handler, _probe):
        raise AssertionError("the broker was reached")

    monkeypatch.setattr(cli, "follow_events", follow)
    with socket.create_server(("127.0.0.1", port)):
        result = run_listener()
    assert result.exit_code == 1
    [line] = [json.loads(line) for line in result.stdout.splitlines()]
    assert line["level"] == "ERROR" and f"health port {port}" in line["message"]


@pytest.mark.usefixtures("broker")
def test_termination_with_a_health_request_in_progress(monkeypatch, port):
    clients = []

    async def follow(_settings, _handler, _probe):
        clients.append(await asyncio.open_connection("127.0.0.1", port))
        clients[0][1].write(b"GET /hea")
        await asyncio.sleep(0.05)
        os.kill(os.getpid(), signal.SIGTERM)
        await asyncio.Event().wait()

    monkeypatch.setattr(cli, "follow_events", follow)
    start = time.monotonic()
    assert run_listener().exit_code == 0
    assert time.monotonic() - start < 1


def test_rebuild_ignores_the_health_port(services, port):
    with socket.create_server(("127.0.0.1", port)):
        assert run().exit_code == 0
    assert services[1].writes
