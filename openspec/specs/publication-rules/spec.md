# publication-rules Specification

## Purpose

Decides whether an entity may be published, from default rules that each institution can override, and explains every decision.

## Requirements

### Requirement: All conditions must pass
An entity SHALL be publishable only if every effective condition for its type passes.

#### Scenario: All conditions pass
- **WHEN** every effective condition for the type of an entity passes
- **THEN** the decision is to publish the entity

#### Scenario: One condition fails
- **WHEN** at least one effective condition fails
- **THEN** the decision is not to publish the entity

### Requirement: Deny by default
The system SHALL decide not to publish an entity whenever it cannot establish that the entity may be published.

#### Scenario: No rule for the type
- **WHEN** a decision is requested for an entity type that has no effective condition
- **THEN** the decision is not to publish the entity

#### Scenario: A condition raises an error
- **WHEN** a condition raises an error while it is evaluated
- **THEN** the decision is not to publish the entity
- **AND** the decision names that condition and states that it raised an error

### Requirement: Decisions are explained
A negative decision SHALL give the identifier of the first failing condition, in the order of the effective list of rules, or a reserved identifier when the refusal comes from a core guarantee.

#### Scenario: Several conditions fail
- **WHEN** two conditions fail for the same entity
- **THEN** the decision gives the identifier of the one that comes first in the effective list

#### Scenario: Refusal by a core guarantee
- **WHEN** an entity is refused because its type has no effective condition
- **THEN** the decision gives a reserved identifier that no rule can use

### Requirement: Default rules apply without configuration
The system SHALL apply its default rules as they are when no institution module is configured.

#### Scenario: No institution module
- **WHEN** no institution module is configured
- **THEN** the effective rules are exactly the default rules, each with the origin `default`

### Requirement: An institution can override rules by identifier
An institution module SHALL be able to replace a default condition, disable one, add its own, replace the public view of an entity type, and discard all the defaults.

#### Scenario: Replace a condition
- **WHEN** the module registers a condition with the identifier of a default one
- **THEN** only the condition of the module is evaluated, with the origin `replaced`

#### Scenario: Disable a condition
- **WHEN** the module disables a default condition
- **THEN** the condition is not evaluated and is listed with the origin `disabled`

#### Scenario: Add a condition
- **WHEN** the module registers a condition with a new identifier that has an institution prefix
- **THEN** the condition is evaluated after the default ones, with the origin `added`

#### Scenario: Discard the defaults
- **WHEN** the defaults are discarded and the module registers no condition for a type
- **THEN** no entity of that type is published

### Requirement: Invalid overrides stop the service
The system SHALL refuse to start when the institution module is invalid, rather than run with rules other than those intended.

#### Scenario: Unknown identifier disabled
- **WHEN** the module disables an identifier that no default condition has
- **THEN** loading the rules fails with an error that gives the identifier

#### Scenario: Added condition without a prefix
- **WHEN** the module registers a new identifier without an institution prefix
- **THEN** loading the rules fails with an error that gives the identifier

#### Scenario: Module not found
- **WHEN** the configured module cannot be imported
- **THEN** loading the rules fails, and the default rules are not used in its place

### Requirement: Overrides are visible
The system SHALL log every replaced or disabled default condition when the rules are loaded, and SHALL provide the effective list of rules with the identifier, the origin and a wording in French for each.

#### Scenario: Overrides are logged
- **WHEN** the module replaces one default condition and disables another
- **THEN** loading the rules logs both identifiers with their origin

#### Scenario: Default wording
- **WHEN** the effective list is requested
- **THEN** every default condition has a French wording

### Requirement: Core guarantees cannot be overridden
No institution module SHALL be able to publish a link to an unpublished entity, bypass denial by default, or make conversion receive anything other than a public view.

#### Scenario: A replaced view keeps an unpublished target
- **WHEN** the public view of an institution module holds a link to a structure that is not published
- **THEN** the link is removed before conversion

#### Scenario: A replaced view invents an employment
- **WHEN** the public view of an institution module presents the membership of a person in a structure as an employment by this structure
- **THEN** the employment is removed before conversion

#### Scenario: A replaced view invents a responsibility
- **WHEN** the public view of an institution module presents the membership or the employment of a person in a structure as a responsibility in this structure
- **THEN** the responsibility is removed before conversion

#### Scenario: A replaced view turns a responsibility into another link
- **WHEN** the public view of an institution module presents the responsibility of a person in a structure as a membership or an employment
- **THEN** this membership or employment is removed before conversion

### Requirement: Decisions are reproducible
Rules SHALL perform no input or output, and SHALL receive the current date and the publication state of other entities from their caller.

#### Scenario: Same input, same decision
- **WHEN** the same entity is evaluated twice with the same date and the same publication state
- **THEN** both decisions are identical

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
