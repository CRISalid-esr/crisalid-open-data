# person-publication Specification

## Purpose

Defines which people are published by default, what is made public about them, and how it is expressed in CERIF.

## Requirements

### Requirement: Default rule for internal people
By default, an internal person SHALL be publishable if they have at least one document, or if they belong to a published research unit and to no doctoral school. This SHALL be a single condition, `PERS-01`. A doctoral school counts whether it is published or not.

#### Scenario: Person with a document
- **WHEN** an internal person has a document and belongs to a doctoral school only
- **THEN** the decision is to publish them

#### Scenario: Member of a research unit
- **WHEN** an internal person without documents belongs to a published research unit and to no doctoral school
- **THEN** the decision is to publish them

#### Scenario: Member of a research unit and of a doctoral school
- **WHEN** an internal person without documents belongs to a published research unit and to a doctoral school
- **THEN** the decision is not to publish them, and it gives `PERS-01`

#### Scenario: Research unit not published
- **WHEN** an internal person without documents belongs to a research unit that is not published, and to no other
- **THEN** the decision is not to publish them

#### Scenario: Neither document nor research unit
- **WHEN** an internal person without documents belongs to an administrative unit only
- **THEN** the decision is not to publish them

### Requirement: The default rule ignores dates
`PERS-01` SHALL NOT depend on the dates of memberships, nor on the current date.

#### Scenario: Ended membership
- **WHEN** the membership of a person in a published research unit has an end date in the past
- **THEN** the decision is the same as without this date

### Requirement: External people are never entities
An external person SHALL NOT be publishable as an entity, whatever the rules of the institution.

#### Scenario: External person with documents
- **WHEN** a decision is requested for an external person who has documents
- **THEN** the decision is not to publish them, and it gives a reserved identifier

### Requirement: Only public identifiers of people are published
The public view of a person SHALL only accept identifiers of these types: ORCID, IdRef, IdHAL (`idhals` and `idhali`) and Scopus. This SHALL hold for the view of an institution module too.

#### Scenario: Internal identifiers
- **WHEN** a person has `eppn`, `local`, `oscar` and ORCID identifiers
- **THEN** their public view holds the ORCID identifier only

#### Scenario: Custom view
- **WHEN** the public view of an institution module tries to include an `eppn` identifier
- **THEN** building the view fails and the person is not published

### Requirement: Source details about people stay private
The public view of a person SHALL have no room for their `uid`, for the variants of their name, which may be former names, or for whether an identifier was validated or authenticated.

#### Scenario: Custom view with a name variant
- **WHEN** the public view of an institution module tries to add a field for name variants
- **THEN** building the view fails and the person is not published

### Requirement: Name of a person
A person SHALL be expressed as a CERIF `Person` with exactly one `Person_Name`, which holds the display name and, if the source gives exactly one structured name, the first and family names. Alternate names SHALL NOT be written.

#### Scenario: One structured name
- **WHEN** a person has a display name and one structured name
- **THEN** their `Person_Name` has a display name, first names and family names

#### Scenario: Several structured names
- **WHEN** a person has a display name and two structured names
- **THEN** their `Person_Name` has the display name only, since nothing tells which of the two is current

#### Scenario: No display name
- **WHEN** a person has one structured name and no display name
- **THEN** their `Person_Name` has first and family names only

#### Scenario: No usable name
- **WHEN** a person has neither a display name nor exactly one structured name
- **THEN** the person is not published, and the decision gives a reserved identifier

#### Scenario: Undetermined language
- **WHEN** the language of a name is undetermined, missing, or not a valid language tag
- **THEN** the name is written with the language tag `und`

### Requirement: Identifiers of people in CERIF
An ORCID identifier SHALL use the CERIF class `ORCID_Identifier`, in the URL form that CERIF prescribes, and SHALL be left out if it does not have this form. The other accepted types SHALL use `Local_Agent_Identifier`, with a value prefixed by the name of the type.

#### Scenario: ORCID
- **WHEN** a person has the ORCID identifier `0000-0002-1825-0097`, as a bare value or as a URL
- **THEN** they have an `ORCID_Identifier` whose value is `https://orcid.org/0000-0002-1825-0097`

#### Scenario: Malformed ORCID
- **WHEN** the ORCID identifier of a person does not have the expected form
- **THEN** it is left out, and the person is still published

#### Scenario: IdHAL
- **WHEN** a person has the `idhals` identifier `prenom-nom`
- **THEN** they have a `Local_Agent_Identifier` whose value is `idhals:prenom-nom`

### Requirement: Memberships of people
The membership of a person in a structure SHALL be expressed as a CERIF `Membership`, with its dates when they are known. Identical memberships SHALL be written once.

#### Scenario: Undated membership
- **WHEN** a published person belongs to a published research unit, without dates
- **THEN** their graph has a `Membership` between the person and the unit, without a date range

#### Scenario: Dated membership
- **WHEN** the membership has a start date and an end date
- **THEN** the `Membership` has a date range with both dates

### Requirement: Employments of people
The employment of a person by a structure SHALL be expressed as a CERIF `Employment`, with its dates and with the code of its position when they are known. Identical employments SHALL be written once.

#### Scenario: Employment with a position
- **WHEN** a published person is employed by a published institution with the position `MCF`
- **THEN** their graph has an `Employment` whose position has the code `MCF` and no title

#### Scenario: External employer
- **WHEN** a published person is employed by an external institution whose public view can be built
- **THEN** their graph has an `Employment` that refers to the address of the external institution

#### Scenario: No position
- **WHEN** an employment has no position
- **THEN** the `Employment` is written without a position

### Requirement: Position codes come from a closed list
The public view of a person SHALL only accept the position codes known to the system. By default, a code that describes a type of contract or an internship (`CDD`, `CDDA`, `CDDB`, `CDDC`, `Stag`) SHALL be left out. An institution module MAY publish these five codes.

#### Scenario: Unknown code
- **WHEN** the position of an employment is not in the list known to the system
- **THEN** the employment is published without a position

#### Scenario: Type of contract
- **WHEN** the position of an employment is `CDD` and the default view applies
- **THEN** the employment is published without a position

### Requirement: Links of people to unpublished structures are left out
A person SHALL have no link to a structure that is not published, and SHALL NOT be attached to another structure in its place.

#### Scenario: Unit not published
- **WHEN** a person who has a document belongs to a unit that is not published
- **THEN** the person is published without this membership

### Requirement: Links of people are written once
The memberships and employments of a person SHALL be written only in the graph of this person, with no inverse triple.

#### Scenario: Structure with members
- **WHEN** a published person belongs to a published research unit and is employed by a published institution
- **THEN** the graphs of the unit and of the institution do not mention the person

### Requirement: No local data in the triples of people
The triples of a person SHALL NOT contain the `uid` of an internal person or structure, nor an `eppn`, `local` or `oscar` identifier.

#### Scenario: Person with memberships
- **WHEN** a person and their research unit both have a `uid` that embeds a local identifier
- **THEN** neither `uid` appears anywhere in the triples of the person
