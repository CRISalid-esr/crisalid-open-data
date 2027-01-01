# Spec Delta

## ADDED Requirements

### Requirement: Person events are consumed
The listener SHALL consume the `created`, `updated` and `deleted` events of people from the `graph` exchange, in interactive and batch modes alike, through the same queue as structure events, and SHALL sync the person that each one names.

#### Scenario: Person updated
- **WHEN** a published person gets an ORCID identifier in the source and an `updated` event is received
- **THEN** their graph holds the identifier

#### Scenario: Unchanged person
- **WHEN** an `unchanged` event names a person
- **THEN** it is acknowledged, and neither the source nor the store receives a request

#### Scenario: External person
- **WHEN** an event names an external person
- **THEN** it is acknowledged, and the store is not modified

#### Scenario: Queue of an earlier version
- **WHEN** the listener starts on a queue that was only bound to structure events
- **THEN** the queue also receives person events, and the messages that were waiting are kept

## MODIFIED Requirements

### Requirement: A message is only a signal
The listener SHALL take from a message its routing key, the `uid` of the entity and its `public_id`, and nothing else. What is published SHALL always come from the source.

#### Scenario: Outdated message
- **WHEN** a message holds a name that has changed again in the source since
- **THEN** the current name is published

#### Scenario: Same message received twice
- **WHEN** a message is delivered twice
- **THEN** the store is the same as after one delivery

#### Scenario: Deletion of a structure that exists
- **WHEN** a `deleted` event names a structure that is still in the source and passes the conditions
- **THEN** the structure is synced like any other and stays published

#### Scenario: Personal data in a message
- **WHEN** the handling of a person event fails
- **THEN** the log gives the `uid` of the person, and neither their name nor their identifiers

### Requirement: A message is acknowledged once handled
The listener SHALL acknowledge a message only after the entity it names and those pointing to it have been synced. A message interrupted before that SHALL be handled again in full, including the entities pointing to it.

#### Scenario: Process killed between two syncs
- **WHEN** the process stops after writing a structure that enters publication, and before syncing those pointing to it
- **THEN** the message is delivered again after a restart, and the structures pointing to it are synced

#### Scenario: Process killed before the members are synced
- **WHEN** the process stops after writing a research unit that enters publication, and before syncing its members
- **THEN** the message is delivered again after a restart, and the members are synced
