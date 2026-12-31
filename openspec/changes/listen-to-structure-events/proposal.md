# Proposal

## Why

Structures only reach the public store through a full pass, so a change in IKG stays invisible until the next one. IKG already announces each change on the `graph` exchange: following these events makes a change visible within minutes. See `docs/intents/init.md`, section 11, step 3.

## What Changes

- Add the `listen` command: a long-running process that consumes structure events and syncs each structure they name, through the same sync as the full pass.
- Declare the queue `crisalid-open-data` and its dead-letter queue `dlq.crisalid-open-data`, bound to structure events only for now.
- Remove the graph of a structure that no longer exists in the source, found through the `public_id` of the message.
- When a structure enters or leaves publication, sync again every structure pointing to it, so that links appear and disappear with it.
- Wait and retry while the source or the store is unreachable, instead of losing messages.
- Add the connection settings of the message broker, required by `listen` only.
- Amend the intent document where IKG turned out to behave differently (see `design.md`, decisions 1, 3 and 4).

Not in this change:

- person and document events: their bindings come with these entity types;
- the `sync` and `rules list` commands;
- the container image, the health check, and the changes in crisalid-deployment (queue definitions, component directory, message catalog).

## Capabilities

### New Capabilities

- `event-listener`: how the service follows the events of the knowledge graph: which ones it consumes, when it acknowledges, retries or sets a message aside, and how it starts, reconnects and stops.

### Modified Capabilities

- `entity-sync`: two requirements are added, for an entity that no longer exists in the source, and for the entities pointing to one that enters or leaves publication.

## Impact

- New code: `app/messaging/`, `app/impact.py`. Changes in `app/pipeline.py` (removal), `app/source/` (search for the structures pointing to another), `app/cli.py`, `app/logs.py` and `app/settings/`.
- New settings: `AMQP_HOST`, `AMQP_PORT`, `AMQP_USER`, `AMQP_PASSWORD`, the names used by the other CRISalid components.
- New dependency: `aio-pika`.
- The broker gets two queues. No change is needed in IKG or Apollo.
