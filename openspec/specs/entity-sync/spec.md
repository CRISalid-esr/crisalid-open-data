# entity-sync Specification

## Purpose

Brings the public graph of one entity in line with its current state in the source: the single path by which data enters or leaves the triple store.

## Requirements

### Requirement: State is read from the source
A sync SHALL read the current state of the entity, and of the entities its publication depends on, from the GraphQL API. It SHALL never write to the source.

#### Scenario: Links with dates
- **WHEN** a structure has a dated membership in another structure
- **THEN** the sync reads the position and the dates of the link with its target

#### Scenario: State of a parent
- **WHEN** a team is part of a research unit
- **THEN** the current state of the unit is read to decide whether the link may be published

### Requirement: An incomplete read is not a decision
The system SHALL treat any error reported by the source, even with partial data, as a failure of the sync. A failed sync SHALL leave the graph of the entity as it is.

#### Scenario: Partial answer
- **WHEN** the source answers with both data and errors
- **THEN** the sync fails and the store is not modified

#### Scenario: Invalid data
- **WHEN** the data of a structure cannot be read as expected
- **THEN** the sync fails, and the error names the structure without repeating the invalid values

### Requirement: A published entity has its whole graph replaced
When an entity is published, the system SHALL replace its named graph as a whole, in a single operation, and SHALL leave no trace of the previous content.

#### Scenario: Property removed in the source
- **WHEN** an acronym was published and no longer exists in the source
- **THEN** it is absent from the graph after the sync

#### Scenario: Same entity synced twice
- **WHEN** an entity that has not changed is synced twice
- **THEN** both graphs are equivalent, without duplicated identifiers or memberships

### Requirement: An unpublished entity has no graph
When the decision is not to publish an entity, the system SHALL delete its named graph if there is one.

#### Scenario: Entity leaving publication
- **WHEN** a published structure no longer passes the conditions
- **THEN** its graph is deleted

#### Scenario: Entity never published
- **WHEN** a structure that has no graph is refused
- **THEN** the sync succeeds and the store is not modified

### Requirement: Shared objects are written with the entity that refers to them
The sync of a published entity SHALL also replace the graph of each external structure that its graph refers to, directly or through another external structure, before writing its own. It SHALL NOT delete the graph of a shared object.

#### Scenario: External supervising institution
- **WHEN** a published research unit has an external institution as supervision
- **THEN** the institution has a graph of its own after the sync

#### Scenario: Reference removed
- **WHEN** a unit no longer refers to an external institution
- **THEN** the sync of the unit leaves the graph of the institution in place

#### Scenario: Reference not published
- **WHEN** the only link to an external structure is an inclusion with an end date, which is not published
- **THEN** no graph is written for the external structure

### Requirement: Any compliant store can be used
The system SHALL only require that the store implement SPARQL 1.1 Protocol for queries and SPARQL 1.1 Graph Store HTTP Protocol for writes, at addresses given by the settings.

#### Scenario: Another store
- **WHEN** the settings give the addresses of another store that implements both protocols
- **THEN** the service works without any change of code

### Requirement: Changes of decision are logged
The system SHALL log to standard output, as one structured line, each entity that enters or leaves publication, with the identifier of the failing condition when it leaves. Unchanged decisions SHALL only be logged at debug level.

#### Scenario: Entity leaving publication
- **WHEN** a structure that had a graph is refused by `STRUCT-01`
- **THEN** a line gives its type, its `uid`, the change and `STRUCT-01`

#### Scenario: Nothing changed
- **WHEN** a published structure is synced again and still published
- **THEN** no line is logged at the default level
