# event-listener Specification

## Purpose

Keeps the triple store in line with the knowledge graph between two full passes, by following the events that the graph publishes on the message broker.

## Requirements

### Requirement: Structure events are consumed
The listener SHALL consume the `created`, `updated` and `deleted` events of structures from the `graph` exchange, in interactive and batch modes alike, and SHALL sync the structure that each one names.

#### Scenario: Structure updated
- **WHEN** the name of a published structure changes in the source and an `updated` event is received
- **THEN** the graph of the structure holds the new name

#### Scenario: Interactive and batch
- **WHEN** the same event is received in interactive mode and in batch mode
- **THEN** both have the same effect

### Requirement: A message is only a signal
The listener SHALL take from a message its routing key, the `uid` of the structure and its `public_id`, and nothing else. What is published SHALL always come from the source.

#### Scenario: Outdated message
- **WHEN** a message holds a name that has changed again in the source since
- **THEN** the current name is published

#### Scenario: Same message received twice
- **WHEN** a message is delivered twice
- **THEN** the store is the same as after one delivery

#### Scenario: Deletion of a structure that exists
- **WHEN** a `deleted` event names a structure that is still in the source and passes the conditions
- **THEN** the structure is synced like any other and stays published

### Requirement: Unchanged events are ignored
The listener SHALL acknowledge `unchanged` events without reading the source or the store.

#### Scenario: Unchanged structure
- **WHEN** an `unchanged` event is received
- **THEN** it is acknowledged, and neither the source nor the store receives a request

### Requirement: A message is acknowledged once handled
The listener SHALL acknowledge a message only after the structure and the structures pointing to it have been synced. A message interrupted before that SHALL be handled again in full, including the structures pointing to it.

#### Scenario: Process killed between two syncs
- **WHEN** the process stops after writing a structure that enters publication, and before syncing those pointing to it
- **THEN** the message is delivered again after a restart, and the structures pointing to it are synced

### Requirement: Messages that cannot be handled are set aside
A message that cannot be read, or whose handling fails for a reason of its own, SHALL go to the dead-letter queue, and the listener SHALL go on with the next one. The failure SHALL be logged as an error without the content of the message.

#### Scenario: Unreadable message
- **WHEN** a message is not valid JSON or names no `uid`
- **THEN** it goes to the dead-letter queue, and the next message is handled

#### Scenario: Invalid data in the source
- **WHEN** the source gives invalid data for the structure named by a message
- **THEN** the message goes to the dead-letter queue, the graph of the structure is kept, and the error gives its `uid`

#### Scenario: Failure on a structure pointing to the one named
- **WHEN** one of the structures to sync again cannot be read
- **THEN** the others are synced, and the message then goes to the dead-letter queue

### Requirement: Unavailable services are waited for
While the source or the store cannot be reached or refuses to answer, the listener SHALL keep the current message and try again, at growing intervals of one minute at most. It SHALL log each failed attempt, and SHALL NOT set the message aside for this reason.

#### Scenario: Store restarted
- **WHEN** the store is unreachable for a few minutes while events arrive
- **THEN** no message goes to the dead-letter queue, and all are handled once the store is back

### Requirement: The listener survives the loss of the broker
Once started, the listener SHALL reconnect to the broker on its own after losing the connection, and SHALL resume consumption without losing a message.

#### Scenario: Broker restarted
- **WHEN** the broker restarts while messages are waiting
- **THEN** the listener reconnects and handles all of them

### Requirement: Queues are durable and dedicated
At startup, the listener SHALL declare a durable queue `crisalid-open-data` and its dead-letter queue `dlq.crisalid-open-data`, so that events published while it is stopped are kept.

#### Scenario: Events published while stopped
- **WHEN** a structure changes while the listener is stopped, after a first start
- **THEN** the change is published once the listener is started again

#### Scenario: Queues already there
- **WHEN** both queues exist with the same properties
- **THEN** the listener starts and uses them

### Requirement: Startup failures are visible
The `listen` command SHALL end with an error status, and a message that names the cause without showing any password, if a setting is missing or if the broker cannot be used at startup.

#### Scenario: Missing broker setting
- **WHEN** `listen` is run without `AMQP_HOST`
- **THEN** it ends with an error status and names the variable

#### Scenario: Full pass without a broker
- **WHEN** `rebuild` is run without any broker setting
- **THEN** it works as before

#### Scenario: Password refused
- **WHEN** the broker refuses the credentials
- **THEN** the command ends with an error status, and the password is not in the logs

### Requirement: Clean stop
On a termination or interruption signal, the listener SHALL stop promptly with a success status. A message being handled SHALL stay in the queue.

#### Scenario: Container stopped
- **WHEN** the process receives a termination signal while handling a message
- **THEN** it ends with a success status, and the message is handled after the next start
