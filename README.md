# CRISalid open data

CRISalid open data publishes the public subset of a CRISalid institutional knowledge graph as linked data, expressed in [CERIF](https://github.com/EuroCRIS/CERIF-Core).

The project is at an early stage: it publishes structures only. It follows the changes of the knowledge graph as they happen, and a full pass, run by hand or on a schedule, brings the whole store in line. See the [intent document](docs/intents/init.md).

## Installation

Python 3.14 or later is required.

```bash
python3.14 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Settings

Settings are read from environment variables. `APP_ENV` selects the environment: `PROD` (default), `DEV`, which also reads a local `.env` file, or `TEST`, which needs no configuration.

For local development, start from the example file:

```bash
cp .env.example .env
export APP_ENV=DEV
```

| Variable | Required | Meaning |
|---|---|---|
| `PUBLIC_BASE_IRI` | yes | Base of all public addresses, such as `https://data.example.org`: an absolute `http` or `https` IRI, without query or fragment |
| `RULES_MODULE` | no | Python module with the publication rules of the institution |
| `RULES_USE_DEFAULTS` | no | `false` discards the default rules (default: `true`) |
| `GRAPHQL_URL` | yes | Address of the GraphQL API of the knowledge graph |
| `GRAPHQL_API_KEY` | no | Key of the GraphQL API, when the server requires one |
| `STORE_QUERY_URL` | yes | Address of the triple store for SPARQL queries (SPARQL 1.1 Protocol) |
| `STORE_GRAPH_URL` | yes | Address of the triple store for named graphs (SPARQL 1.1 Graph Store HTTP Protocol) |
| `AMQP_HOST` | by `listen` | RabbitMQ broker on which the knowledge graph publishes its events |
| `AMQP_PORT` | no | Port of the broker (default: `5672`) |
| `AMQP_USER`, `AMQP_PASSWORD` | by `listen` | Account on the broker, allowed to declare, bind and read the queues below |

## Development triple store

`docker/docker-compose.yaml` runs [Oxigraph](https://github.com/oxigraph/oxigraph) for local development only, reachable from the local machine at the addresses given in `.env.example`:

```bash
docker compose -f docker/docker-compose.yaml up -d
docker compose -f docker/docker-compose.yaml down      # -v also deletes the data
```

Any store that implements SPARQL 1.1 Protocol and SPARQL 1.1 Graph Store HTTP Protocol can be used instead, by changing the settings.

## Full pass

```bash
python -m app.cli rebuild --dry-run              # print every decision and deletion, write nothing
python -m app.cli rebuild --dry-run --triples    # also print the triples; the output is TriG
python -m app.cli rebuild
```

The full pass syncs every structure of the knowledge graph, deletes the graphs left over in the store, then looks for forbidden data in it. The store is never emptied, so it stays available meanwhile.

**The store must be dedicated to this service**: the full pass deletes every named graph that is not at an address of its own, including those written with another `PUBLIC_BASE_IRI`. Always start with a dry run on a store that has not been used yet, and after any change of settings or rules.

- Logs are written to standard output, one JSON object per line; in a dry run, to standard error. They hold internal identifiers, as does the report of a dry run: do not publish them.
- The exit status is 1 if a structure could not be synced, if the source or the store could not be reached, or if forbidden data was found; otherwise 0.
- If the knowledge graph gives no structure at all while the store holds graphs, nothing is deleted. To really unpublish everything, clear the store by hand.

## Following changes

```bash
python -m app.cli listen
```

This long-running process consumes the structure events of the `graph` exchange. A message only says which structure to sync: what is published is always read from the GraphQL API. When a structure enters or leaves publication, those that point to it are synced too.

On a first start, run `listen` first, then `rebuild` while it is running: the queue keeps what changes from then on, and the full pass handles everything that happened before.

- While the source or the store is unreachable, the current message is retried, at intervals of one minute at most. A lost connection to the broker is restored.
- `SIGTERM` and `SIGINT` stop the process at once, with exit status 0. The message being handled stays in the queue.
- The exit status is 1 if a setting is missing or if the broker cannot be used at startup.
- Logs are written as for the full pass.

Two durable queues are declared: `crisalid-open-data` and `dlq.crisalid-open-data`. If the listener is stopped for good, delete both, otherwise the first one keeps filling up.

A message that cannot be handled goes to `dlq.crisalid-open-data`, and an error in the logs gives the `uid` and the reason. These messages are there for diagnosis and are never replayed: fix the cause, run `rebuild`, which does the work they stood for, then purge the queue. They hold internal data: do not publish them.

## Documentation

- [Publication rules](docs/rules.md), and how an institution overrides them
- [Structure types](docs/structure-types.md) used in the published data

## Tests

Tests need no running service. Run them from the project root:

```bash
APP_ENV=TEST pytest
pylint --rcfile=.pylintrc app/
```

The tests of the store run in memory. They can also be run by hand against a real store, which must be empty: here a second Oxigraph, deleted afterwards.

```bash
OXIGRAPH_PORT=7879 docker compose -p store-test -f docker/docker-compose.yaml up -d
APP_ENV=TEST STORE_UNDER_TEST=http://127.0.0.1:7879 pytest tests/test_store/test_store.py tests/test_store/test_forbidden.py
docker compose -p store-test -f docker/docker-compose.yaml down -v
```
