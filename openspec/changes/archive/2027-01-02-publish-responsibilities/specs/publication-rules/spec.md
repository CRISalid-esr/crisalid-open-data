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

#### Scenario: A replaced view invents a responsibility
- **WHEN** the public view of an institution module presents the membership or the employment of a person in a structure as a responsibility in this structure
- **THEN** the responsibility is removed before conversion

#### Scenario: A replaced view turns a responsibility into another link
- **WHEN** the public view of an institution module presents the responsibility of a person in a structure as a membership or an employment
- **THEN** this membership or employment is removed before conversion
