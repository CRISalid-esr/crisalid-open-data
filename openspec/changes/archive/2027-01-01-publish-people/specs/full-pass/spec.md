# Spec Delta

## MODIFIED Requirements

### Requirement: Unknown graphs are deleted
The store is dedicated to the service. The full pass SHALL delete every named graph whose IRI the service could not have built with the current settings, or whose type of entity it does not sync, and SHALL log each deletion as a warning.

#### Scenario: Base of public addresses changed
- **WHEN** the store holds graphs written with another `PUBLIC_BASE_IRI`
- **THEN** the full pass deletes them, and the structures have graphs at their new addresses

#### Scenario: Source unreachable
- **WHEN** the store holds an unknown graph and the source becomes unreachable during the pass
- **THEN** the unknown graph is not deleted

#### Scenario: Type that is not synced
- **WHEN** the store holds a graph at the address of a person, while the service does not sync people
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
- **WHEN** a graph holds a `Membership` or an `Employment` whose actor is missing, or is not the entity of this graph
- **THEN** the check reports it

#### Scenario: Link written in the graph of its owner
- **WHEN** the actor of every `Membership` and `Employment` of a graph is the entity of this graph
- **THEN** the check does not report it
