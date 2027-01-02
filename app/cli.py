"""
Command line. Options and exit status only: the work is done elsewhere.
"""
import asyncio
import signal
import sys
from typing import Annotated, Dict, Tuple

import httpx
import typer
from loguru import logger
from pydantic import ValidationError

from app.config import get_app_settings
from app.health import HealthPortError, serve_health
from app.logs import configure_logging
from app.mapping.iris import PublicIris
from app.messaging.handler import SignalHandler
from app.messaging.listener import ConsumptionProbe, ListenerError, listen as follow_events
from app.pipeline import Pipeline
from app.rebuild import FullPass
from app.rules.engine import RuleEngine
from app.rules.entity_types import PERSON, STRUCTURE
from app.rules.loader import load_rules
from app.rules.registry import RulesError, RuleSet
from app.settings.app_settings import AppSettings
from app.source.base import EntitySource
from app.source.graphql_client import GraphQLClient
from app.source.people import GraphQLPeople
from app.source.structures import GraphQLStructures
from app.store.base import RdfStore
from app.store.dry_run import DryRunStore
from app.store.http import HttpStore

_TIMEOUT_SECONDS = 30
_CLOSING_SECONDS = 1

# Detailed tracebacks show local variables, which may hold data or the API key
app = typer.Typer(pretty_exceptions_enable=False, no_args_is_help=True)


@app.callback()
def main() -> None:
    """Publish the public subset of a CRISalid knowledge graph as linked data."""


@app.command()
def rebuild(
        dry_run: Annotated[bool, typer.Option(
            "--dry-run", help="Print every decision and deletion, and write nothing."
        )] = False,
        triples: Annotated[bool, typer.Option(
            "--triples", help="With --dry-run, also print the triples. The output is TriG."
        )] = False,
) -> None:
    """Sync every entity, then delete the graphs left over in the store."""
    if triples and not dry_run:
        raise typer.BadParameter("--triples requires --dry-run")
    # In a dry run, standard output is for the report
    configure_logging(sys.stderr if dry_run else sys.stdout)
    settings, rules = _configuration()
    if not asyncio.run(_rebuild(settings, rules, dry_run, triples)):
        raise typer.Exit(1)


@app.command()
def listen() -> None:
    """Follow the events of the knowledge graph, and sync what they name, until stopped."""
    configure_logging(sys.stdout)
    settings, rules = _configuration()
    if missing := settings.missing_broker_settings:
        logger.error("Invalid configuration: missing {}", ", ".join(missing))
        raise typer.Exit(1)
    try:
        asyncio.run(_listen(settings, rules))
    except ListenerError as error:
        logger.error("The message broker cannot be used: {}", error)
        raise typer.Exit(1) from error
    except HealthPortError as error:
        logger.error("{}", error)
        raise typer.Exit(1) from error


def _configuration() -> Tuple[AppSettings, RuleSet]:
    """Load the settings and the rules, or end the command."""
    try:
        settings = get_app_settings()
        return settings, load_rules(settings)
    except (ValidationError, RulesError) as error:
        logger.error("Invalid configuration: {}", error)
        raise typer.Exit(1) from error


async def _listen(settings: AppSettings, rules: RuleSet) -> None:
    loop, task, stopped = asyncio.get_running_loop(), asyncio.current_task(), False

    def stop() -> None:
        nonlocal stopped
        stopped = True
        task.cancel()
        # Again if closing takes long: a broker that does not answer would block each step
        loop.call_later(_CLOSING_SECONDS, stop)

    # Stopping at once is safe: a graph is replaced in one request, and the message being
    # handled was not acknowledged
    for number in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(number, stop)
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
            pipeline = Pipeline(
                _sources(client, settings), _store(client, settings),
                RuleEngine(rules), PublicIris(settings.public_base_iri),
            )
            probe = ConsumptionProbe()
            async with serve_health(settings.health_port, probe.is_consuming):
                await follow_events(settings, SignalHandler(pipeline), probe)
    except (asyncio.CancelledError, Exception):  # pylint: disable=broad-exception-caught
        # Closing the connection may also fail
        if not stopped:
            raise
    logger.info("Listener stopped")


def _sources(
        client: httpx.AsyncClient, settings: AppSettings
) -> Dict[str, EntitySource]:
    """The sources by entity type: a type without one is neither read nor written."""
    graphql = GraphQLClient(client, settings.graphql_url, settings.graphql_api_key)
    return {STRUCTURE: GraphQLStructures(graphql), PERSON: GraphQLPeople(graphql)}


def _store(client: httpx.AsyncClient, settings: AppSettings) -> RdfStore:
    return HttpStore(client, settings.store_query_url, settings.store_graph_url)


async def _rebuild(
        settings: AppSettings, rules: RuleSet, dry_run: bool, triples: bool
) -> bool:
    async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
        sources, store = _sources(client, settings), _store(client, settings)
        engine, iris = RuleEngine(rules), PublicIris(settings.public_base_iri)
        if not dry_run:
            return (await FullPass(Pipeline(sources, store, engine, iris)).run()).succeeded

        def report(line: str) -> None:
            # As comments, so that the whole output is valid TriG
            print(f"# {' '.join(line.split())}" if triples else line)

        store = DryRunStore(store)
        summary = await FullPass(Pipeline(sources, store, engine, iris), report, True).run()
        if triples:
            print(store.to_trig())
        for line in summary.lines():
            report(line)
        return summary.succeeded


if __name__ == "__main__":
    app()
