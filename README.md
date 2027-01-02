# CRISalid open data

CRISalid open data publishes the public subset of a CRISalid institutional knowledge graph as linked data, expressed in [CERIF](https://github.com/EuroCRIS/CERIF-Core).

The project is at an early stage: it publishes structures and people. It follows the changes of the knowledge graph as they happen, and a full pass, run by hand or on a schedule, brings the whole store in line. See the [intent document](docs/intents/init.md).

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
| `HEALTH_PORT` | no | Port on which `listen` answers `GET /health` (default: none, no port is opened; `8080` in the container image) |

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

The full pass syncs every internal structure of the knowledge graph, then every internal person, deletes the graphs left over in the store, then looks for forbidden data in it. The store is never emptied, so it stays available meanwhile.

**The store must be dedicated to this service**: the full pass deletes every named graph that is not at an address of its own, including those written with another `PUBLIC_BASE_IRI`. Always start with a dry run on a store that has not been used yet, and after any change of settings or rules.

**People are published by default**: every internal person who passes [`PERS-01`](docs/rules.md#default-conditions), with their name, public identifiers, memberships, employments and organizational responsibilities, past and future ones included. Before the first pass with people, or with a version that adds something to what is published about them, run a dry run and read the decisions about them. To hold them back, disable the condition in the [rules module](docs/rules.md) of the institution: without a condition, nobody is published, and the next full pass deletes the graphs of those who were.

```python
def register(registry):
    registry.disable("PERS-01")
```

**Responsibilities may hold free text**: the title of a responsibility is its own labels when it has any, which nobody checks before publication. Read them in a dry run with `--triples` first. An institution can publish the labels of positions only, with [its own public view](docs/rules.md#writing-a-module). To add responsibilities to a store that is already in use:

1. check that the GraphQL API exposes `responsibilities` on people; otherwise every read of a person fails, and the store is left as it is;
2. run `rebuild --dry-run --triples` and read the responsibilities;
3. deploy, then run `rebuild`: no event signals the existing ones.

To go back, deploy the previous version and run `rebuild`. When the labels of a position change in the knowledge graph, no event says so: old and new titles coexist until the next full pass.

- Logs are written to standard output, one JSON object per line; in a dry run, to standard error. They hold internal identifiers, as does the report of a dry run: do not publish them.
- The exit status is 1 if a structure or a person could not be synced, if the source or the store could not be reached, or if forbidden data was found; otherwise 0.
- If the knowledge graph gives no structure at all while the store holds graphs, or no internal person while the store holds graphs of people, the pass stops before writing or deleting anything. To really unpublish everything, clear the store by hand.

## Following changes

```bash
python -m app.cli listen
```

This long-running process consumes the structure and person events of the `graph` exchange. A message only says which structure or person to sync: what is published is always read from the GraphQL API. When a structure enters or leaves publication, the structures that point to it, its members, its employees and those who hold a responsibility in it are synced too. For a large institution this takes a while, and the next messages wait.

On a first start, run `listen` first, then `rebuild` while it is running: the queue keeps what changes from then on, and the full pass handles everything that happened before.

- While the source or the store is unreachable, the current message is retried, at intervals of one minute at most. A lost connection to the broker is restored.
- `SIGTERM` and `SIGINT` stop the process at once, with exit status 0. The message being handled stays in the queue.
- The exit status is 1 if a setting is missing or if the broker cannot be used at startup.
- Logs are written as for the full pass.

Two durable queues are declared: `crisalid-open-data` and `dlq.crisalid-open-data`. If the listener is stopped for good, delete both, otherwise the first one keeps filling up.

The listener adds its bindings to the queue at startup and never removes any. To go back to a version that only knows structures, stop the listener and remove the binding `event.people.person.*.*` from the queue `crisalid-open-data`: otherwise the earlier version sends every person event to the dead-letter queue. The `rebuild` of that version then deletes the graphs of people.

A message that cannot be handled goes to `dlq.crisalid-open-data`, and an error in the logs gives the `uid` and the reason. These messages are there for diagnosis and are never replayed: fix the cause, run `rebuild`, which does the work they stood for, then purge the queue. They hold internal data: do not publish them.

## Container image

The image `crisalidesr/crisalid-open-data` runs `listen` by default. It is configured by the environment variables above, here in a file named `open-data.env`, and works without root rights and with a read-only filesystem.

```bash
docker run -d --name open-data --read-only --env-file open-data.env crisalidesr/crisalid-open-data:dev
```

Other commands are given in full. The full pass runs in the container of the listener, or in one of its own, whose exit status is that of the pass:

```bash
docker exec open-data python -m app.cli rebuild
docker run --rm --read-only --env-file open-data.env crisalidesr/crisalid-open-data:dev python -m app.cli rebuild
```

To use a [rules module](docs/rules.md), mount its directory and name the module. Here `rules/my_institution.py`:

```bash
docker run -d --name open-data --read-only --env-file open-data.env \
  -v "$PWD/rules:/rules:ro" -e PYTHONPATH=/rules -e RULES_MODULE=my_institution \
  crisalidesr/crisalid-open-data:dev
```

### Health check

In the image, `listen` answers `GET /health` on port 8080 (`HEALTH_PORT`): status 200 while it consumes its queue, 503 otherwise. It stays healthy while it waits for the source or the store, since a restart would not help. A broker that hangs without closing the connection is only noticed after about 3 minutes.

Do not publish this port: `python -m app.healthcheck`, run in the container, asks the endpoint and ends with status 0 or 1. The image declares no health check of its own, because `rebuild` has no endpoint. With Docker Compose, add this to the service of the listener:

```yaml
healthcheck:
  test: [ "CMD", "python", "-m", "app.healthcheck" ]
  interval: 30s
  timeout: 5s
  retries: 5
  start_period: 30s
```

With Kubernetes, add this to its container:

```yaml
livenessProbe:
  httpGet:
    path: /health
    port: 8080
  initialDelaySeconds: 30
  periodSeconds: 30
  timeoutSeconds: 5
  failureThreshold: 5
```

The endpoint gives the state of the moment, so the number of failures must leave time for a restart of the broker: about two minutes here. Kubernetes restarts an unhealthy listener, which then cannot start until the broker is back: no message is lost, but raise `failureThreshold` if longer outages are expected.

### Published tags

| Tags | Published on |
|---|---|
| `dev`, `<major>.<minor>-dev` | each push to `dev-main`; the version is that of `pyproject.toml` |
| `<major>.<minor>.<patch>`, `<major>.<minor>`, `<major>`, `latest` | each git tag `v<major>.<minor>.<patch>` |

The label `org.opencontainers.image.revision` gives the commit. The dependencies are not pinned: for a stable deployment, use a full version tag, which is built once.

Publishing requires two secrets in the GitHub repository, `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`.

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
