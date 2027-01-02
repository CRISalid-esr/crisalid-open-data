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

### Requirement: An entity missing from the source has no graph
When an event names an internal structure or person that no longer exists in the source, the system SHALL delete the graph designated by the `public_id` of the event, if there is one, and SHALL log the change like any other departure from publication.

#### Scenario: Structure deleted
- **WHEN** a published structure no longer exists in the source and an event gives its `public_id`
- **THEN** its graph is deleted

#### Scenario: Person deleted
- **WHEN** a published person no longer exists in the source and an event gives their `public_id`
- **THEN** their graph is deleted

#### Scenario: No public identifier
- **WHEN** an event names a structure that does not exist in the source and gives no `public_id`
- **THEN** the store is not modified

#### Scenario: Source unreachable
- **WHEN** the source cannot tell whether the structure exists
- **THEN** no graph is deleted

### Requirement: Entities pointing to a changed one are synced again
When an event makes an entity enter or leave publication, the system SHALL sync every internal entity that points to it, whatever its type, directly or through external structures. This SHALL also apply to each entity that enters or leaves publication as a result.

#### Scenario: Parent entering publication
- **WHEN** a published team is part of a research unit that enters publication
- **THEN** the graph of the team has a link to the unit, without any event about the team

#### Scenario: Parent leaving publication
- **WHEN** a research unit that has a published team leaves publication
- **THEN** the graph of the team no longer mentions the unit

#### Scenario: Parent deleted
- **WHEN** a structure no longer exists in the source, and graphs of the store still mention it
- **THEN** the entities of these graphs are synced, and no graph mentions it any more

#### Scenario: Chain of publications
- **WHEN** an institution module publishes teams only if their unit is published, and the unit leaves publication
- **THEN** the team leaves publication too, and the structures pointing to the team are synced

#### Scenario: Structures pointing to each other
- **WHEN** two structures point to each other and one enters publication
- **THEN** each is synced once, and the handling ends

#### Scenario: Decision unchanged
- **WHEN** a published structure is updated and stays published
- **THEN** the entities pointing to it are not synced

#### Scenario: Research unit entering publication
- **WHEN** a research unit enters publication, and one of its members has no document and belongs to no doctoral school
- **THEN** the member is published, without any event about them

#### Scenario: Research unit leaving publication
- **WHEN** a research unit leaves publication, and has a member with a document and a member without any
- **THEN** the first stays published without the membership, and the second has no graph any more

#### Scenario: Employer leaving publication
- **WHEN** an institution leaves publication
- **THEN** the graphs of the people it employs no longer mention it

#### Scenario: Structure and person with the same uid
- **WHEN** a person has the same `uid` as a structure that enters publication, without any link to it
- **THEN** the entities pointing to the structure are synced, and the person is not taken for it

#### Scenario: Structure with a director entering publication
- **WHEN** a structure enters publication, and a published person holds a responsibility in it without being its member or its employee
- **THEN** the graph of the person has this responsibility, without any event about them

#### Scenario: Structure with a director leaving publication
- **WHEN** this structure leaves publication
- **THEN** the person stays published, and their graph no longer mentions the structure

### Requirement: People are synced like structures
The system SHALL sync an internal person by the same path as a structure: read their current state and that of the structures they depend on, decide, then replace or delete their graph.

#### Scenario: Person published
- **WHEN** an internal person who passes `PERS-01` is synced
- **THEN** their graph holds their name, public identifiers, memberships, employments and organizational responsibilities as the source gives them

#### Scenario: Person refused
- **WHEN** a person who has a graph no longer passes the conditions
- **THEN** their graph is deleted, and a line of the log gives their type, their `uid` and the failing condition

#### Scenario: External employer
- **WHEN** a published person is employed by an external institution
- **THEN** the institution has a graph of its own after the sync

#### Scenario: Invalid data
- **WHEN** the data of a person cannot be read as expected
- **THEN** the sync fails, the store is not modified, and the error gives the `uid` of the person without repeating the invalid values

### Requirement: External people are not synced
The system SHALL write no graph for an external person, and SHALL NOT treat their existence in the source as an error.

#### Scenario: Sync of an external person
- **WHEN** a sync is requested for a person who is external in the source
- **THEN** it succeeds and the store is not modified
