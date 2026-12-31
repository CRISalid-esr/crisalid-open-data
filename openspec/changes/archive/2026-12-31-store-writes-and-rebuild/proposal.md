# Proposal

## Why

The service can decide which structures are public and convert them to CERIF, but it reads nothing and writes nothing. IKG now gives every internal structure a `public_id` and the GraphQL API exposes it, so structures can be published for the first time. See `docs/intents/init.md`, section 11, step 2.

## What Changes

- Read structures from the GraphQL API: the list of structures, one structure in full, and one structure by its public address.
- Add the sync of one structure, the single code path of the service: read, decide, convert, then replace or delete its named graph, along with the graphs of the external structures it refers to.
- Add the triple store behind an interface, with an implementation for any store that speaks SPARQL 1.1 Protocol and Graph Store Protocol, one in memory for tests, and one for dry runs.
- Add the `rebuild` command: sync every structure of the source, then remove the graphs left over in the store, without ever emptying it.
- Add `rebuild --dry-run`: print every decision and its reason, and write nothing.
- Look for forbidden data in the store at the end of each full pass.
- Log changes of decision to standard output as structured lines, and end each pass with a summary.
- Add a development triple store (Oxigraph) in `docker/`.
- Fix a gap in the rules engine: a link to an external structure is kept even if that structure cannot be published. Such links are now left out.

Not in this change:

- the RabbitMQ listener, and with it the re-sync of neighbours when an entity enters or leaves publication. A full pass does not need it, since it syncs everything;
- the `sync` command, which would leave neighbours outdated without that re-sync, and the `rules list` command;
- people and documents;
- the public proxy, the container image and the schedule of the full pass.

## Capabilities

### New Capabilities

- `entity-sync`: how one entity is read, decided on, and written to or removed from the triple store, with the shared objects it refers to.
- `full-pass`: how the whole store is brought in line with the source, cleaned of leftovers and checked, for real or as a dry run.

### Modified Capabilities

- `structure-publication`: a link to an external structure that cannot be published is left out, like any other link to an unpublished structure.

## Impact

- New code: `app/source/`, `app/store/`, `app/pipeline.py`, `app/rebuild.py`, `app/cli.py`. Small change in `app/rules/engine.py`.
- New settings: `GRAPHQL_URL`, `GRAPHQL_API_KEY`, `STORE_QUERY_URL`, `STORE_GRAPH_URL`.
- New dependencies: `httpx` and `typer`; `pytest-asyncio` for development.
- The GraphQL API must expose `public_id` (already on its `dev` image). No change in IKG, Apollo or crisalid-deployment.
