# Spec Delta

## ADDED Requirements

### Requirement: People are synced like structures
The system SHALL sync an internal person by the same path as a structure: read their current state and that of the structures they depend on, decide, then replace or delete their graph.

#### Scenario: Person published
- **WHEN** an internal person who passes `PERS-01` is synced
- **THEN** their graph holds their name, public identifiers, memberships and employments as the source gives them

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

## MODIFIED Requirements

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
