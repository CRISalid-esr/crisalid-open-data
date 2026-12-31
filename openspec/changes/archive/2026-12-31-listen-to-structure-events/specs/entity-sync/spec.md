# Spec Delta

## ADDED Requirements

### Requirement: An entity missing from the source has no graph
When an event names an internal structure that no longer exists in the source, the system SHALL delete the graph designated by the `public_id` of the event, if there is one, and SHALL log the change like any other departure from publication.

#### Scenario: Structure deleted
- **WHEN** a published structure no longer exists in the source and an event gives its `public_id`
- **THEN** its graph is deleted

#### Scenario: No public identifier
- **WHEN** an event names a structure that does not exist in the source and gives no `public_id`
- **THEN** the store is not modified

#### Scenario: Source unreachable
- **WHEN** the source cannot tell whether the structure exists
- **THEN** no graph is deleted

### Requirement: Entities pointing to a changed one are synced again
When an event makes an entity enter or leave publication, the system SHALL sync every internal entity that points to it, directly or through external structures. This SHALL also apply to each entity that enters or leaves publication as a result.

#### Scenario: Parent entering publication
- **WHEN** a published team is part of a research unit that enters publication
- **THEN** the graph of the team has a link to the unit, without any event about the team

#### Scenario: Parent leaving publication
- **WHEN** a research unit that has a published team leaves publication
- **THEN** the graph of the team no longer mentions the unit

#### Scenario: Parent deleted
- **WHEN** a structure no longer exists in the source, and graphs of the store still mention it
- **THEN** the structures of these graphs are synced, and no graph mentions it any more

#### Scenario: Chain of publications
- **WHEN** an institution module publishes teams only if their unit is published, and the unit leaves publication
- **THEN** the team leaves publication too, and the structures pointing to the team are synced

#### Scenario: Structures pointing to each other
- **WHEN** two structures point to each other and one enters publication
- **THEN** each is synced once, and the handling ends

#### Scenario: Decision unchanged
- **WHEN** a published structure is updated and stays published
- **THEN** the structures pointing to it are not synced
