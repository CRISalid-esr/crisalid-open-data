# Tasks

## 1. Setup

- [x] 1.1 Add `aio-pika>=10.2,<11` to `pyproject.toml`; verify that installation succeeds in the virtual environment and that the existing tests pass
- [x] 1.2 Add the optional settings `AMQP_HOST`, `AMQP_PORT` (default 5672), `AMQP_USER` and `AMQP_PASSWORD` (never shown), blank values counting as missing, and document them in `.env.example` and the README; verify with tests that settings load without them and that the password does not appear when they are printed

## 2. Sync of missing entities and neighbours

- [x] 2.1 Add `find_referrers(uid)` to the source interface, the GraphQL implementation and the fake source; verify with synthetic answers: links of both kinds, several pages, internal and external referrers, none
- [x] 2.2 Add `Pipeline.remove(uid, public_id)`, with its log line; verify with tests for an existing graph, no graph, and an identifier that is not a UUID
- [x] 2.3 Implement `app/impact.py`: neighbours from the source, or from the store for a missing structure, going through external structures; verify with tests for both, for a chain and a loop of external structures, and for a graph whose structure no longer exists either
- [x] 2.4 State in `docs/rules.md` when a change of a parent reaches its children; verify that it agrees with the `entity-sync` delta

## 3. Handling of one message

- [x] 3.1 Implement `app/messaging/signals.py`; verify with synthetic messages: each action and mode, null and missing `public_id`, invalid JSON, missing `uid`, unknown routing key, and an error that does not repeat the content
- [x] 3.2 Implement the handler: sync, removal, neighbours synced once each; verify with a test for each scenario of the `entity-sync` delta, on the in-memory store and the fake source, and for an `unchanged` event that reads nothing
- [x] 3.3 Add the retries of design decision 6 and the forced sync of neighbours of decision 5; verify with a simulated clock: a source, then a store, that comes back, the growth and limit of the delay, an interruption between a structure and its neighbours, and a failing neighbour that does not prevent the others

## 4. Listener

- [x] 4.1 Implement `app/messaging/listener.py`: declarations, consumption one message at a time, acknowledgement or rejection; verify with fake messages: success, rejection without requeue, acknowledgement refused after a lost connection, and logs without any content of the message
- [x] 4.2 Pass the warnings and errors of the standard `logging` module on to `loguru`; verify with a test that such a record gives one JSON line, without a traceback
- [x] 4.3 Add the `listen` command, with its exit statuses and the handling of signals; verify with command tests for a missing setting, an unreachable broker, a termination signal, and `rebuild` without broker settings
- [x] 4.4 Document in the README the `listen` command, the first start (`listen`, then `rebuild`), the dead-letter queue and what to do with it, and update the description of the project; verify that the commands run as written

## 5. Integration checks

- [x] 5.1 On a throwaway RabbitMQ container, with a fake source and an in-memory store, publish synthetic messages; verify the bindings and arguments of design decision 2, a rejected message in the dead-letter queue, a restart of the broker, a termination while a message is handled, a second start on existing queues, and that deleting the queue under the listener does not leave it silently idle. Remove the container afterwards
- [x] 5.2 On the local stack, start `listen` on the development store after a `rebuild`, and ask the user to send `updated` events with the command line of IKG, since this service never publishes on the bus; verify that they are acknowledged, that the store does not change, and that a following `rebuild` changes no decision and deletes nothing. Keep the output out of versioned files, then stop the listener and delete its two queues, with the agreement of the user
- [x] 5.3 Amend `docs/intents/init.md`: `deleted` events are re-read, neighbours are also found through external structures, bindings are added with each entity type, structure events are never `unchanged` in practice, and the open question about them is settled for structures; verify that sections 4 to 10 agree with the specifications
- [x] 5.4 Run `APP_ENV=TEST pytest` and `pylint --rcfile=.pylintrc app/`; verify that both succeed
