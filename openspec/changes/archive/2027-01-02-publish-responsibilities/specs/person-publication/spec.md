# Spec Delta

## ADDED Requirements

### Requirement: Responsibilities of people
An organizational responsibility of a person in a structure SHALL be expressed as a `Responsibility`, also typed as a CERIF `Involvement`, with the code of its position, and with its dates when they are known. It SHALL have no address of its own. Identical responsibilities SHALL be written once.

#### Scenario: Dated responsibility
- **WHEN** a published person is director (`D30`) of a published research unit from 2019-09-01 to 2023-08-31
- **THEN** their graph has a node typed `Responsibility` and `Involvement`, between the person and the unit, with a position whose code is `D30` and a date range with both dates

#### Scenario: Undated responsibility
- **WHEN** the responsibility has no dates
- **THEN** it is written without a date range

#### Scenario: Past or future responsibility
- **WHEN** the responsibility has ended, or has not started yet
- **THEN** it is published with its dates, whatever the current date

#### Scenario: Successive responsibilities
- **WHEN** a person held the same position in the same structure during two separate periods
- **THEN** their graph has two responsibilities, each with its own dates

### Requirement: Responsibility codes come from a closed list
The public view of a person SHALL only accept responsibilities whose generic code is one of `P00`, `P10`, `P50`, `P51`, `P70`, `P71`, `D30`, `D35`, `J60`, `F10`, `J61`, `R00`, `R40`, `H40`. By default, a responsibility with any other code SHALL be left out as a whole. This SHALL hold for the view of an institution module too.

#### Scenario: Access-control position
- **WHEN** a published person holds a responsibility with the generic code `TECH_ADMIN` or `FUNC_ADMIN`
- **THEN** the person is published without this responsibility

#### Scenario: Unknown code
- **WHEN** the generic code of a responsibility is not in the list
- **THEN** the responsibility is left out, and the person is still published

#### Scenario: Custom view with an access-control position
- **WHEN** the public view of an institution module tries to include a responsibility with the code `TECH_ADMIN`
- **THEN** building the view fails and the person is not published

### Requirement: Local position codes are not published
The code of a published responsibility SHALL be the generic code of its position. The local code SHALL NOT appear in the triples.

#### Scenario: Local position
- **WHEN** a responsibility has the position `D30/DIR_LABO`, whose label is "Directeur·rice de laboratoire"
- **THEN** its position has the code `D30` and the title "Directeur·rice de laboratoire", and `DIR_LABO` appears nowhere

### Requirement: Title of a responsibility
By default, the title of a responsibility SHALL be its own labels if it has any that is not blank, and the labels of its position otherwise. The two SHALL NOT be combined, even in different languages.

#### Scenario: No label of its own
- **WHEN** a responsibility has no label of its own, and its position has a French and an English label
- **THEN** its position has both labels as titles, with their languages

#### Scenario: Label of its own in one language
- **WHEN** a responsibility has the French label "Directrice par intérim", and its position has a French and an English label
- **THEN** its only title is "Directrice par intérim", in French

#### Scenario: No label at all
- **WHEN** neither the responsibility nor its position has a usable label
- **THEN** the responsibility is published with its code and without a title

### Requirement: A responsibility does not make a person public
Holding a responsibility SHALL NOT, by default, make a person publishable.

#### Scenario: Secretary general without documents
- **WHEN** an internal person holds the responsibility `P50` in a published institution, has no document and belongs to no research unit
- **THEN** the decision is not to publish them, and it gives `PERS-01`

## MODIFIED Requirements

### Requirement: Links of people are written once
The memberships, employments and responsibilities of a person SHALL be written only in the graph of this person, with no inverse triple.

#### Scenario: Structure with members
- **WHEN** a published person belongs to a published research unit and is employed by a published institution
- **THEN** the graphs of the unit and of the institution do not mention the person

#### Scenario: Structure with a director
- **WHEN** a published person holds a responsibility in a published research unit
- **THEN** the graph of the unit does not mention the person
