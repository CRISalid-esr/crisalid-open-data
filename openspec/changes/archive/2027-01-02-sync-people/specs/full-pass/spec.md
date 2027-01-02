# Spec Delta

## MODIFIED Requirements

### Requirement: Every entity of the source is synced
The full pass SHALL list every internal structure and every internal person of the source, and sync each one as if an event had been received for it, structures first. External structures SHALL only be written through the entities that refer to them, and external people SHALL NOT be listed.

#### Scenario: Structure that became publishable
- **WHEN** a structure without a graph now passes the conditions
- **THEN** it has a graph after the full pass

#### Scenario: External structure nobody refers to
- **WHEN** no published entity refers to an external structure
- **THEN** it has no graph after the full pass

#### Scenario: Person that became publishable
- **WHEN** a person without a graph got a first document since the last pass
- **THEN** they have a graph after the full pass

#### Scenario: External structure referred to by a person only
- **WHEN** the only reference to an external institution is the employment of a published person
- **THEN** the institution has a graph after the full pass

#### Scenario: External people
- **WHEN** the source holds external people
- **THEN** they are neither counted in the summary nor given a graph

#### Scenario: Links during the first pass with people
- **WHEN** a full pass publishes a person and their research unit for the first time
- **THEN** the graph of the unit is written before that of the person

### Requirement: A failure never causes a deletion
The system SHALL NOT delete a graph because the source or the store could not be read. It SHALL remove leftovers only after listing the source completely, and SHALL stop if the source lists no entity of a type of which the store holds graphs.

#### Scenario: One entity cannot be read
- **WHEN** the sync of one structure fails
- **THEN** its graph is kept, the pass goes on, and the command ends with an error status

#### Scenario: Source unreachable during the pass
- **WHEN** the source becomes unreachable
- **THEN** the pass stops without removing leftovers, and the command ends with an error status

#### Scenario: Empty source
- **WHEN** the source lists no internal structure while the store holds named graphs
- **THEN** the pass stops without deleting anything, and the command ends with an error status

#### Scenario: No person in the source
- **WHEN** the source lists structures but no internal person, while the store holds graphs of people
- **THEN** the pass stops without writing or deleting anything, and the command ends with an error status that names the type

#### Scenario: First pass with people
- **WHEN** the store holds graphs of structures and none of people
- **THEN** the pass runs to its end, whether or not the source lists people
