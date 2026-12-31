# Spec Delta

## MODIFIED Requirements

### Requirement: Links to unpublished structures are left out
A structure SHALL have no link to a structure that is not published, and SHALL NOT be attached to a more distant ancestor in its place. This SHALL also hold for an external structure whose public view cannot be built.

#### Scenario: Parent not published
- **WHEN** an institution module excludes support units, and an administrative unit is part of a support unit that is part of an institution
- **THEN** the administrative unit is published without any inclusion link

#### Scenario: External structure that cannot be published
- **WHEN** a research unit has an external institution as supervision, and the public view of that institution cannot be built
- **THEN** the unit is published without the link to that institution
