# public-iris Specification

## Purpose

Gives each published object a stable public address that reveals no local identifier and from which the object can be found again in the source.

## Requirements

### Requirement: IRI structure
The IRI of an object SHALL be `{PUBLIC_BASE_IRI}/{kind}/{identifier}`, and the named graph of an entity SHALL have the same IRI as the entity.

#### Scenario: Internal structure
- **WHEN** the base is `https://data.example.org` and an internal structure has the `public_id` `5b0f6c1e-8d2a-4f37-9c64-1e7a90b3d852`
- **THEN** its IRI is `https://data.example.org/structure/5b0f6c1e-8d2a-4f37-9c64-1e7a90b3d852`

#### Scenario: Base with a trailing slash
- **WHEN** the base is configured with a trailing slash
- **THEN** the IRIs are the same as without it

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

### Requirement: Structure types have shared IRIs
The IRI of a structure type SHALL be `https://crisalid.org/ns/{list}/{code}`, where the list is `structure-type` or `national-structure-type`. It SHALL be the same for every institution, and SHALL NOT be configurable.

#### Scenario: Two institutions
- **WHEN** two institutions with different values of `PUBLIC_BASE_IRI` each publish a structure whose national type is `UFR`
- **THEN** both structures have the type `https://crisalid.org/ns/national-structure-type/UFR`

#### Scenario: The two lists do not collide
- **WHEN** a structure of kind `team` has the national type `TEAM`
- **THEN** its two type IRIs differ by their list, and not only by the case of the code

### Requirement: Identifiers are encoded
Identifiers SHALL be percent-encoded so that each one is a single path segment.

#### Scenario: Identifier that is a URL
- **WHEN** an identifier is `http://example.org/a b`
- **THEN** its path segment is `http%3A%2F%2Fexample.org%2Fa%20b`

### Requirement: IRIs can be read back
The system SHALL recover the kind and the identifier of an object from any IRI it has built, and SHALL reject any other IRI.

#### Scenario: Round trip
- **WHEN** an IRI built by the system is parsed
- **THEN** the original kind and identifier are returned

#### Scenario: Foreign IRI
- **WHEN** an IRI that does not start with the configured base is parsed
- **THEN** parsing fails

### Requirement: The base is required and valid
The system SHALL refuse to start without a valid `PUBLIC_BASE_IRI`, an absolute `http` or `https` IRI without query or fragment.

#### Scenario: Missing or relative base
- **WHEN** `PUBLIC_BASE_IRI` is missing or relative
- **THEN** loading the settings fails with an error that names it
