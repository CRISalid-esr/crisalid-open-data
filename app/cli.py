"""
Command line. Options and exit status only: the work is done elsewhere.
"""
import asyncio
import sys
from typing import Annotated

import httpx
import typer
from loguru import logger
from pydantic import ValidationError

from app.config import get_app_settings
from app.logs import configure_logging
from app.mapping.iris import PublicIris
from app.pipeline import Pipeline
from app.rebuild import FullPass
from app.rules.engine import RuleEngine
from app.rules.loader import load_rules
from app.rules.registry import RulesError, RuleSet
from app.settings.app_settings import AppSettings
from app.source.graphql_client import GraphQLClient
from app.source.structures import GraphQLStructures
from app.store.base import RdfStore
from app.store.dry_run import DryRunStore
from app.store.http import HttpStore

_TIMEOUT_SECONDS = 30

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
    try:
        settings = get_app_settings()
        rules = load_rules(settings)
    except (ValidationError, RulesError) as error:
        logger.error("Invalid configuration: {}", error)
        raise typer.Exit(1) from error
    if not asyncio.run(_rebuild(settings, rules, dry_run, triples)):
        raise typer.Exit(1)


async def _rebuild(
        settings: AppSettings, rules: RuleSet, dry_run: bool, triples: bool
) -> bool:
    async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
        source = GraphQLStructures(
            GraphQLClient(client, settings.graphql_url, settings.graphql_api_key)
        )
        store: RdfStore = HttpStore(client, settings.store_query_url, settings.store_graph_url)
        engine, iris = RuleEngine(rules), PublicIris(settings.public_base_iri)
        if not dry_run:
            return (await FullPass(Pipeline(source, store, engine, iris)).run()).succeeded

        def report(line: str) -> None:
            # As comments, so that the whole output is valid TriG
            print(f"# {' '.join(line.split())}" if triples else line)

        store = DryRunStore(store)
        summary = await FullPass(Pipeline(source, store, engine, iris), report, True).run()
        if triples:
            print(store.to_trig())
        for line in summary.lines():
            report(line)
        return summary.succeeded


if __name__ == "__main__":
    app()
