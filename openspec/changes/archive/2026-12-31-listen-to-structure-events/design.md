# Design

## Context

`Pipeline.sync(uid)` reads, decides, converts and writes one structure, and says whether it entered or left publication. This change calls it from messages, and adds what a full pass did not need. Motivation and scope are in `proposal.md`.

Checked during design:

*In the code of IKG*
- A structure event is sent after the change is committed, and its payload is read from the graph when it is sent.
- IKG never deletes a structure. A `deleted` event is only sent by its command line, while the structure is still in the graph.
- A structure received from the directory always gives a `created` or `updated` event, even when nothing changed. `unchanged` is only sent by the command line.
- External structures created from the registry give `created` events too. The payload has no `external` field, although the message catalog documents one; `public_id` is null for them.

*On the running stack*
- `graph` and `dlx.graph` exist as durable topic exchanges, and the consumers of `graph` use the queue arguments of decision 2.
- `organizationUnits` accepts `OR: [{ part_of_SOME: … }, { member_of_SOME: … }]`, which gives the same structures as following the links the other way round.

*On a throwaway RabbitMQ 4.3.1, with `aio-pika` 10.2 and Python 3.14*
- `connect_robust` fails at once if the first connection fails, and without showing the password. Later, it reconnects on its own, including after a restart of the broker, and the queue iterator goes on.
- After a loss, acknowledging a message already received raises `ChannelInvalidStateError`. The message comes back with `redelivered` set.
- A rejected message reaches the dead-letter queue with the queue name as its routing key; the original key is only in the `x-death` header.

## Goals / Non-Goals

**Goals:**
- `Pipeline.sync` keeps its behaviour: the full pass and the listener share it.
- Everything but the connection is tested without a broker.

**Non-Goals:**
- Parallel handling. Messages are handled one at a time, which avoids two syncs writing the same graph. Revisit with documents.
- Replaying dead letters. They serve diagnosis; the next full pass does the work they stood for.

## Decisions

### 1. Flow

```
RabbitMQ --> decode --> Signal(uid, action, public_id)
                              | unchanged: ack
                              v
                    pipeline.sync(uid)
                              | not in the source, and a public_id:
                              |    pipeline.remove(uid, public_id)
                              v
              entered, left, or handled before?
                              | yes: neighbours, each through pipeline.sync,
                              |      and theirs if they change in turn
                              v
                             ack
```

| Module | Role |
|---|---|
| `app/messaging/signals.py` | routing key and body to `Signal`; no I/O |
| `app/messaging/handler.py` | one signal: sync, neighbours, retries |
| `app/messaging/listener.py` | connection, queues, ack and reject: the only module that imports `aio_pika` |
| `app/impact.py` | which entities point to another one; those that cannot be identified are reported, so that the others are still synced |

The entity type and the action come from the routing key, the rest from `fields`. The model of the message ignores every other field.

The queue is bound to `event.structures.structure.*.*` only, where the intent lists people and documents too. Their events would be consumed for nothing, and publishing these types will need a full pass anyway.

### 2. Queue declaration

The listener declares what it needs, as IKG does, so that it works before crisalid-deployment lists the queue. Arguments must be the same in both places, or RabbitMQ refuses the declaration:

| Object | Properties |
|---|---|
| exchanges `graph`, `dlx.graph` | topic, durable |
| `crisalid-open-data` | durable; `x-consumer-timeout: 43200000`, `x-dead-letter-exchange: dlx.graph`, `x-dead-letter-routing-key: crisalid-open-data` |
| `dlq.crisalid-open-data` | durable; `x-consumer-timeout: 43200000`; bound to `dlx.graph` with `crisalid-open-data` |

Names are constants, not settings: the intent fixes them.

### 3. `deleted` is re-read like the rest

The intent says that nothing is re-read on `deleted`. But the only such events sent today are about structures that still exist: removing their graph would unpublish a structure that the next full pass publishes again, and the structures pointing to it, whose links are computed from the source, would keep dead links meanwhile.

So every action but `unchanged` is handled the same way: read the source, and if the structure is not there, delete the graph at the `public_id` of the message. This also covers an `updated` event that arrives after a deletion, and makes the order of messages irrelevant.

The cost: if IKG one day sends `deleted` before committing the deletion, the graph may stay until the next full pass. IKG will have to send it afterwards.

*Alternative:* trust the message, as in the intent. Rejected for the reasons above.

`Pipeline.remove(uid, public_id)` takes the `uid` for its log line only. It checks the form of the identifier through `StructureRef`, deletes the graph if there is one, and returns an outcome. A `public_id` that is not a UUID makes the message invalid. A missing or null one means that the structure was never published.

### 4. Neighbours

| Case | Where neighbours are found |
|---|---|
| the structure exists | GraphQL: a new `find_referrers(uid)`, paged like the list |
| it no longer exists | the store: `graphs_mentioning(iri)`, addresses read back and turned into `uid`s with `find_uid` |

An external structure has no sync of its own: its graph is written by the entities that refer to it. When a neighbour is external, its own neighbours are looked for instead, until internal ones are found. No external structure carries a link today, but nothing in the model prevents it.

Each `uid` is synced at most once per message. This is enough, since a decision depends on the source and not on the state of the store, and it guarantees an end when structures point to each other.

After a removal, neighbours are always looked for, whether or not a graph was deleted: it takes one query, and repairs what an interrupted attempt left.

For a short time, a graph may have a link to a structure that has just left. Syncing neighbours before the deletion would avoid it, at the cost of splitting `sync`. Accepted.

### 5. Interrupted messages

A sync only reports a change the first time. If the process stops between the sync of a structure and that of its neighbours, the second attempt sees no change and would skip them. So neighbours are also synced when the message is `redelivered`, and on every retry of decision 6. This goes all the way down: a neighbour may have changed before the interruption too, so its own neighbours are synced even if it reports no change. Messages that were merely waiting in a lost connection are flagged too: useless syncs, but harmless.

### 6. Failures

| Failure | Effect |
|---|---|
| Source or store unavailable (`SourceUnavailableError`, `StoreUnavailableError`) | retry the whole message after 1 s, then twice as long each time, up to 60 s, without limit |
| `SourceError`, `StoreError`, unreadable message, anything unexpected | reject without requeue: dead-letter queue |
| The same on a neighbour | the other neighbours are synced, then the message is rejected |
| Acknowledgement refused after a lost connection | warning; the message comes back |

An outage would otherwise send every waiting message to the dead-letter queue within seconds. The retry has no limit because these errors concern the service, not the message. If one message did cause them every time, it would hold the queue: each attempt is logged as an error, and the queue grows visibly.

*Alternative:* requeue the message. It would come back at once, in a loop without any pause.

### 7. Start and stop

`listen` checks its settings, connects, declares, then consumes with a prefetch of 10. Any failure before consumption gives exit status 1: the container restarts, and a wrong setting is visible. Broker settings are optional in `AppSettings`, since `rebuild` does not need them; `listen` names the missing ones.

`SIGTERM` and `SIGINT` cancel the current handling at once. This is safe: each graph is replaced in one request, and the message was not acknowledged. The cancellation is repeated every second until the process ends: closing the consumer, then the connection, would otherwise wait for a broker that does not answer.

### 8. Logs

A line at info level when consumption starts, then those of the sync. Errors give the routing key, the `uid` and the reason, never the body, which holds names of people. Only the type of an unexpected error is logged, since its message may hold data.

`aio-pika` uses the standard `logging` module: its warnings and errors are passed on to `loguru`, so that they are JSON lines too, without tracebacks.

### 9. `aio-pika`

`aio-pika` 10, asynchronous like the rest and already used by IKG (version 9).

## Risks / Trade-offs

- [The full pass and the listener are two processes: one may overwrite the other with a slightly older read] → The window is the time between a read and its write. Fixed by the next event or pass.
- [The full pass may delete a shared graph that the listener has just referred to] → Reported by the checks of the pass as a dead link, and fixed by the next sync or pass. Atomic deletion would need SPARQL Update, which the design avoids.
- [The checks of a pass may report a dead link that the listener is about to fix] → Same: a failed pass followed by a successful one needs no action.
- [An institution rule that looks at a property of a parent other than its publication is not applied to children when the parent changes] → Only at the next full pass; stated in `docs/rules.md`.
- [A directory load sends an `updated` event for every structure] → Each costs a few short requests; the queue absorbs them.
- [IKG binds its own dead-letter queue to `dlx.graph` with `#`, so it also receives a copy of our dead letters] → No effect on this service. To be fixed in IKG.

## Migration Plan

1. Start `listen`, which creates the queue.
2. Run `rebuild`, for everything that happened before.
3. Add the queue to crisalid-deployment, with the arguments of decision 2.

To go back, stop the process and delete both queues, which would otherwise fill up. The full pass keeps working alone.
