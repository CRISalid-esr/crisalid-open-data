import json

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
