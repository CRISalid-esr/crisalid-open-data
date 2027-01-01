# Spec Delta

## MODIFIED Requirements

### Requirement: Core guarantees cannot be overridden
No institution module SHALL be able to publish a link to an unpublished entity, bypass denial by default, or make conversion receive anything other than a public view.

#### Scenario: A replaced view keeps an unpublished target
- **WHEN** the public view of an institution module holds a link to a structure that is not published
- **THEN** the link is removed before conversion

#### Scenario: A replaced view invents an employment
- **WHEN** the public view of an institution module presents the membership of a person in a structure as an employment by this structure
- **THEN** the employment is removed before conversion

## ADDED Requirements

### Requirement: Conditions depend on earlier types only
A condition SHALL only be able to ask whether an entity of its own type or of an earlier type is published, in this order: structures, people. Asking about a later type SHALL be an error of the condition.

#### Scenario: Person depending on a structure
- **WHEN** a condition for people asks whether a structure of the person is published
- **THEN** it receives the decision that applies to this structure

#### Scenario: Structure depending on a person
- **WHEN** a condition for structures asks whether a person is published
- **THEN** the structure is not published, and the decision names the condition and states that it raised an error

### Requirement: Entities of different types are never confused
The system SHALL identify an entity by its type and its `uid` together.

#### Scenario: Same uid
- **WHEN** a person and a structure have the same `uid`, and only the structure is publishable
- **THEN** the structure is published and the person is not
