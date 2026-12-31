# structure-publication Specification

## Purpose

Defines which structures are published by default, what is made public about them, and how it is expressed in CERIF.

## Requirements

### Requirement: Default rule for internal structures
By default, every internal structure of a known kind SHALL be publishable.

#### Scenario: Published types
- **WHEN** an internal structure is an institution, an institution subdivision, a doctoral school, a research unit, a support unit, an administrative unit, a teaching unit, a unit subdivision or a team
- **THEN** the decision is to publish it

#### Scenario: Unit of unknown kind
- **WHEN** an internal structure is a unit with none of the known kinds of unit
- **THEN** the decision is not to publish it

#### Scenario: Several known kinds
- **WHEN** an internal structure carries the labels of two known kinds, such as a research unit and a support unit
- **THEN** the decision is not to publish it, since its kind cannot be established

### Requirement: External structures are shared objects
An external structure SHALL be convertible through a public view of its own, whatever its type, and SHALL NOT be submitted to the conditions for internal structures.

#### Scenario: External institution
- **WHEN** an external institution is the target of a link from a published structure
- **THEN** the link is kept and the institution has a graph of its own

### Requirement: Only public identifiers are published
A public view SHALL only accept identifiers of these types: ROR, ISNI, Wikidata, RNSR, UAI, IdRef, SIREN, SIRET and Scopus. This SHALL hold for the view of an institution module too.

#### Scenario: Local identifier
- **WHEN** a structure has a `local` identifier and a ROR identifier
- **THEN** its public view holds the ROR identifier only

#### Scenario: Unknown type
- **WHEN** a structure has an identifier of a type that is not in the list
- **THEN** the identifier is left out

#### Scenario: Custom view
- **WHEN** the public view of an institution module tries to include a `local` identifier
- **THEN** building the view fails and the structure is not published

### Requirement: Description in CERIF
A structure SHALL be expressed as a CERIF `Organisation_Unit`, with its long labels as names, its short labels as acronyms, and its descriptions, each with its language.

#### Scenario: Labels in two languages
- **WHEN** a structure has a long label in French and one in English
- **THEN** it has two names, each with its language tag

#### Scenario: Undetermined language
- **WHEN** the language of a label is undetermined, missing, or not a valid language tag
- **THEN** the label is written with the language tag `und`

### Requirement: Structure types
A structure SHALL have a `dcterms:type` for its kind and, when it is known, another for its national type. Both values SHALL be IRIs of the CRISalid namespace. `dcterms:type` SHALL be the only property outside CERIF and RDF in the triples.

#### Scenario: Research unit with a national type
- **WHEN** a structure is a research unit whose national type is `UMR`
- **THEN** its types are `https://crisalid.org/ns/structure-type/research_unit` and `https://crisalid.org/ns/national-structure-type/UMR`

#### Scenario: No national type
- **WHEN** a structure is an institution without a national type
- **THEN** its only type is `https://crisalid.org/ns/structure-type/institution`

#### Scenario: Unknown national type
- **WHEN** the national type of a structure is not in the list known to the system
- **THEN** it is left out, and the structure is still published

### Requirement: Identifiers in CERIF
ROR, ISNI and Wikidata identifiers SHALL use their dedicated CERIF class, in the URL form that CERIF prescribes. The other accepted types SHALL use `Local_Agent_Identifier`, with a value prefixed by the name of the scheme.

#### Scenario: ROR
- **WHEN** a structure has the ROR identifier `0abcdef12`
- **THEN** it has a `ROR_Identifier` whose value is `https://ror.org/0abcdef12`

#### Scenario: National identifier
- **WHEN** a structure has the UAI identifier `0000000X`
- **THEN** it has a `Local_Agent_Identifier` whose value is `uai:0000000X`

### Requirement: Inclusion links
The inclusion of a structure in another SHALL be expressed with the CERIF `isPartOf` property, without dates, since this property cannot carry any. An inclusion that has an end date, past or future, SHALL be left out.

#### Scenario: Undated inclusion
- **WHEN** a published team is part of a published research unit, without dates
- **THEN** the graph of the team has one `isPartOf` triple to the unit

#### Scenario: Start date only
- **WHEN** the inclusion has a start date and no end date
- **THEN** the graph has the `isPartOf` triple, and the start date does not appear

#### Scenario: End date
- **WHEN** the inclusion has an end date
- **THEN** the graph has no triple for this inclusion

### Requirement: Membership and supervision links
The membership of a structure in another SHALL be expressed as a CERIF `Membership`, with the supervision type as the code of its position and with its dates, when they are known.

#### Scenario: Main supervision with a start date
- **WHEN** a research unit has an institution as main supervision since 2020-01-01
- **THEN** the graph of the unit has a `Membership` whose position has the code `main_supervision` and whose date range starts on 2020-01-01

#### Scenario: Neither dates nor position
- **WHEN** a membership has no date and no supervision type
- **THEN** the `Membership` has neither a date range nor a position

### Requirement: Links to unpublished structures are left out
A structure SHALL have no link to a structure that is not published, and SHALL NOT be attached to a more distant ancestor in its place. This SHALL also hold for an external structure whose public view cannot be built.

#### Scenario: Parent not published
- **WHEN** an institution module excludes support units, and an administrative unit is part of a support unit that is part of an institution
- **THEN** the administrative unit is published without any inclusion link

#### Scenario: External structure that cannot be published
- **WHEN** a research unit has an external institution as supervision, and the public view of that institution cannot be built
- **THEN** the unit is published without the link to that institution

### Requirement: Links are written once
A link SHALL be written only in the graph of the structure that carries it, with no inverse triple.

#### Scenario: Parent structure
- **WHEN** a research unit has a published team
- **THEN** the graph of the unit does not mention the team

### Requirement: No local data in the triples
The triples of a structure SHALL NOT contain the `uid` of an internal structure, nor give a `local` identifier as an identifier or within an IRI, whether the structure is the subject or the target of a link. A public text, such as an acronym, MAY happen to be equal to a `local` identifier.

#### Scenario: Internal parent
- **WHEN** a team and its parent unit both have a `uid` that embeds a local identifier
- **THEN** neither `uid` appears anywhere in the triples of the team

#### Scenario: Acronym equal to a local identifier
- **WHEN** the short label of a structure has the same value as its `local` identifier
- **THEN** the value is published as an acronym, and not as an identifier
