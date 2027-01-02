# full-pass Specification

## Purpose

Brings the whole triple store in line with the source and the current rules, removes what no longer belongs there, and checks that nothing forbidden is public.

## Requirements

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

### Requirement: The store stays available
The full pass SHALL NOT empty the store. The graph of an entity that is published before and after the pass SHALL be available throughout.

#### Scenario: Query during a pass
- **WHEN** a published structure is queried while a full pass is running
- **THEN** its previous or its new description is returned, never an empty or partial one

### Requirement: Leftover entity graphs are checked before deletion
After the syncs, the system SHALL check against the source each entity graph that the pass has not handled. It SHALL delete the graph if the entity no longer exists, and sync the entity otherwise.

#### Scenario: Lost deletion
- **WHEN** a structure was deleted from the source and its graph is still in the store
- **THEN** the full pass deletes the graph

#### Scenario: Structure created during the pass
- **WHEN** a graph was written by another process after the source was listed, for a structure that exists
- **THEN** the full pass syncs the structure and does not delete its graph for being unknown

#### Scenario: Public identifier replaced
- **WHEN** the `public_id` of a structure was replaced in the source
- **THEN** the graph at the former address is deleted, and the structure has a graph at the new one

### Requirement: Unreferenced shared objects are removed
The full pass SHALL delete the graph of a shared object that no entity graph refers to, directly or through other shared objects.

#### Scenario: Last reference removed
- **WHEN** the only unit that referred to an external institution no longer does
- **THEN** the full pass deletes the graph of the institution

#### Scenario: Shared objects referring to each other
- **WHEN** two external structures refer to each other and no entity graph refers to either
- **THEN** both graphs are deleted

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

### Requirement: Unknown graphs are deleted
The store is dedicated to the service. The full pass SHALL delete every named graph whose IRI the service could not have built with the current settings, or whose type of entity it does not sync, and SHALL log each deletion as a warning.

#### Scenario: Base of public addresses changed
- **WHEN** the store holds graphs written with another `PUBLIC_BASE_IRI`
- **THEN** the full pass deletes them, and the structures have graphs at their new addresses

#### Scenario: Source unreachable
- **WHEN** the store holds an unknown graph and the source becomes unreachable during the pass
- **THEN** the unknown graph is not deleted

#### Scenario: Type that is not synced
- **WHEN** the store holds a graph at the address of a document, while the service does not sync documents
- **THEN** the full pass deletes it, with a warning

### Requirement: The store is checked for forbidden data
After each full pass that writes, the system SHALL look for forbidden data in the store. It SHALL report what it finds without repeating the forbidden values, and the command SHALL then end with an error status.

#### Scenario: Link to an object without a graph
- **WHEN** a graph refers to a public address that has no graph
- **THEN** the check reports it

#### Scenario: Internal structure not designated by a public identifier
- **WHEN** the address of an internal structure does not end with a UUID
- **THEN** the check reports it

#### Scenario: Identifier of an unexpected type
- **WHEN** a graph holds a `Local_Agent_Identifier` without the prefix of a public type
- **THEN** the check reports it

#### Scenario: Property outside the model
- **WHEN** a graph holds a property that is neither in CERIF nor in RDF, other than `dcterms:type`
- **THEN** the check reports it

#### Scenario: Internal person not designated by a public identifier
- **WHEN** the address of a person does not end with a UUID
- **THEN** the check reports it

#### Scenario: Internal identifier of a person
- **WHEN** a graph holds a `Local_Agent_Identifier` whose value starts with `eppn:`
- **THEN** the check reports it

#### Scenario: Public identifier of a person
- **WHEN** a graph holds a `Local_Agent_Identifier` whose value starts with `idhals:`
- **THEN** the check does not report it

#### Scenario: Link written in the graph of another entity
- **WHEN** a graph holds a `Membership`, an `Employment` or a `Responsibility` whose actor is missing, or is not the entity of this graph
- **THEN** the check reports it

#### Scenario: Link written in the graph of its owner
- **WHEN** the actor of every `Membership`, `Employment` and `Responsibility` of a graph is the entity of this graph
- **THEN** the check does not report it

#### Scenario: Responsibility with a forbidden code
- **WHEN** a graph holds a `Responsibility` whose position has a code outside the closed list, such as `TECH_ADMIN`, or has no code
- **THEN** the check reports it

#### Scenario: Responsibility with an accepted code
- **WHEN** the position of every `Responsibility` of a graph has a code of the closed list
- **THEN** the check does not report it

### Requirement: The pass ends with a summary
The full pass SHALL end with a summary that gives, per entity type, the number of entities published, refused by each condition and failed, and the number of graphs deleted.

#### Scenario: Refusals by two conditions
- **WHEN** some structures are refused by one condition and others by a second one
- **THEN** the summary gives a count for each condition

### Requirement: Dry run
In dry-run mode, the full pass SHALL print to standard output every decision with its reason, and every graph that would be deleted, and SHALL write nothing to the store. On request, it SHALL also print the triples that would be written.

#### Scenario: Refused structure
- **WHEN** a dry run meets a structure refused by `STRUCT-01`
- **THEN** its line gives its `uid`, the refusal and `STRUCT-01`

#### Scenario: Same result as a real pass
- **WHEN** a dry run is followed by a real pass, with the same source, store and rules
- **THEN** the real pass writes and deletes the graphs that the dry run announced

#### Scenario: Nothing is written
- **WHEN** a dry run ends
- **THEN** the store has received no write request
