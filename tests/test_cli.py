import asyncio
import json
import os
import signal
import socket

import pytest
from rdflib import Dataset
from typer.testing import CliRunner

from app import cli
from app.config import get_app_settings
from tests.fakes import FakeSource
from tests.test_evaluation import LAB, TEAM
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
    async def follow(_settings, _handler):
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
    async def follow(_settings, _handler):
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
