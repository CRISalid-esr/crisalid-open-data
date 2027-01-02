# Spec Delta

## MODIFIED Requirements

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
