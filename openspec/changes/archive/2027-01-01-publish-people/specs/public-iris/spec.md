# Spec Delta

## MODIFIED Requirements

### Requirement: The identifier is fixed per kind of object
The IRI of an internal structure or of an internal person SHALL use its `public_id`, and that of an external structure its `uid`. The system SHALL NOT fall back from one to the other.

#### Scenario: External structure
- **WHEN** an external structure has the `uid` `uai-0000000X`
- **THEN** its IRI is `{PUBLIC_BASE_IRI}/external-structure/uai-0000000X`

#### Scenario: Internal structure without public_id
- **WHEN** an internal structure has no `public_id`
- **THEN** no IRI is built and the structure is not published
- **AND** the decision gives a reserved identifier for this reason

#### Scenario: Internal person
- **WHEN** an internal person has the `public_id` `5b0f6c1e-8d2a-4f37-9c64-1e7a90b3d852`
- **THEN** their IRI is `{PUBLIC_BASE_IRI}/person/5b0f6c1e-8d2a-4f37-9c64-1e7a90b3d852`

#### Scenario: Internal person without public_id
- **WHEN** an internal person has no `public_id`
- **THEN** no IRI is built and the person is not published
- **AND** the decision gives a reserved identifier for this reason

#### Scenario: External person
- **WHEN** the IRI of an external person is requested
- **THEN** no IRI is built, whatever identifiers the person has
