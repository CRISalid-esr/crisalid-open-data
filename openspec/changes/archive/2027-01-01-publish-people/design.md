# Design

## Context

See `proposal.md` for the motivation. What shapes the approach:

- The engine, the evaluation, the sync, the full pass and the listener name structures throughout. Entities are identified by their `uid` alone, although a person and a structure may have the same one.
- GraphQL gives `has_documents`, which ignores duplicates awaiting removal, and the labels of the structures a person is linked to.
- The structured names of a person have no order and no mark for the current one. The display name is a single value on the person.
- The dates of memberships and employments are in the GraphQL schema, but IKG does not store them yet.
- An employment holds the code of a position, not its title. The employer may be an external institution.

## Goals / Non-Goals

**Goals:**
- One engine for all entity types, in which a new type is a declaration and not a branch.
- For people, guarantees held by the public model and by the core, as for structures.
- The same triples as before for structures.

**Non-Goals:**
- A source of people, or any person-specific code in the sync, the full pass or the listener.
- Preparing the code for responsibilities, documents or departures beyond reading optional dates.

## Decisions

### 1. How far the refactoring goes

| Part | In this change |
|---|---|
| References, addresses, registry, engine, evaluation, shared conversion helpers | Generic, and proven by a second type |
| Sync, full pass, impact, listener | Take the entity type as a parameter; only structures are plugged in |

The second group has no second case until people are read from GraphQL. Going further now would be designing for a guess. What is left to the next change: the queue binding of people, the people who point to a structure, the large number of syncs when an institution changes, and a check for an empty source per type.

*Alternative:* leave the second group untouched. Rejected: its interfaces depend on those of the first, and would have to change anyway.

### 2. An entity type is a declaration

Each type declares its name, its source and public models, how its reference is built, its rank in the order of dependencies, and its links. Links map each field of the public view to the fields of the source that may feed it:

| Type | Public field | Source fields |
|---|---|---|
| Structure | `part_of`, `member_of` | `part_of`, `member_of`, both for each |
| Person | `memberships` | `memberships` |
| Person | `employments` | `employments` |

The core prunes a link whose target is not published, or is not in the matching source fields. For people, a membership cannot become an employment. For structures, the two kinds of link stay interchangeable for an institution module, as today.

An external structure keeps its own type, with a view and no condition. An external person has no type at all: the core refuses them with a reserved identifier, `CORE-EXTERNAL`, before any rule is read.

### 3. Entities are identified by type and `uid`

This applies to loaded entities, decisions, outcomes, failures and the entities already handled for a message. Logs and the report of a dry run already give the type.

### 4. References and addresses

`StructureRef` and `StructureScope` become `EntityRef` and `EntityKind`, with the kinds `structure`, `external-structure` and `person`. The model still refuses anything but a UUID for internal kinds. The links of a public view only accept the two kinds of structure as targets.

`PublicIris` can then read back the address of a person. The full pass must not take this as a graph it knows: a type is known if a source is plugged in for it, and other graphs are deleted as unknown, as before. Likewise, `impact.py` only follows kinds that are shared objects, instead of everything that is not an internal structure.

### 5. Evaluation across types

Loading starts from any entity and follows its links: for a person, their structures, then the structures these refer to. Sources are given by type, and the decision on each entity is made once.

The context given to a condition is built for the type of the entity being decided, and refuses questions about a later type. Without this, a structure condition asking about a person would fail or not depending on where loading started.

### 6. `PERS-01`

- Documents are tested first, so that a person who has one does not depend on any structure.
- A research unit must be of the kind `research_unit`, as `STRUCT-01` understands it, and be published.
- A doctoral school is recognised by its label alone, even if the structure carries the labels of two kinds or is not published: for an exclusion, the cautious reading is the wide one.

### 7. Public view of a person

`PublicPerson` has a reference, a name, identifiers, memberships and employments. It is closed to any other field, like `PublicStructure`.

- **Identifiers** have an enumeration of their own. Sharing that of structures would allow a ROR on a person.
- **The name is required**, with at least one text that is not blank. A person without one gives an invalid view, hence `CORE-INVALID-VIEW`.
- **Position codes** are an enumeration of the codes known to IKG. The five codes that describe a contract or an internship are accepted by the model but left out by the default view: whether to publish them is a choice of the institution, not a matter of leaking internal data.

The source model reads neither the `validated` flag nor anything else that is not used.

*Alternative for several structured names:* keep the one that matches the display name. Rejected for now: it adds a comparison of texts, and a wrong match could publish a former name.

### 8. Conversion

The helpers for texts, identifiers, dates and involvements move out of `app/mapping/structures.py` to a module shared by both conversions. `Membership` and `Employment` only differ by their class.

| Source | CERIF |
|---|---|
| Name | `Person#name` → `Person_Name`: `displayName`, `firstNames`, `familyNames` |
| ORCID | `ORCID_Identifier#orcidId`, as `https://orcid.org/…` |
| IdRef, IdHAL, Scopus | `Local_Agent_Identifier#localId`, prefixed by `idref:`, `idhals:`, `idhali:`, `scopus:` |
| Membership | `Membership`: `Activity#hasActor` the person, `Involvement#involvesActorIn` the structure, `Activity#dateRange` |
| Employment | The same with `Employment`, and `Involvement#position` with a `Position#code` |

- The display name has no language in the source, and gets `und`, as a structure label without one.
- The existing clean-up of identifiers removes hyphens, which an ORCID needs: each scheme gets its own. The form of an ORCID is that of the CERIF datatype. Its checksum is not verified, like that of an ISNI.
- Links that are equal once in the public view are written once.

`MAPPING_VERSION` does not change, since the same view of a structure gives the same triples. The test that requires every declared CERIF term to be used now covers both conversions.

### 9. Search for forbidden data

The accepted prefixes of `Local_Agent_Identifier` become those of structures and people together, and the test on addresses covers both internal kinds. This comes now, before any person can be written, so that the guard is there first.

### 10. One owner per link

A dependent object, such as a membership, is written in the graph of one entity only. The conversion ensures it by construction: it fills one graph, from the public view of one entity. Nothing would report a mistake, though, so the search for forbidden data gets a check: in each graph, every `Membership` and `Employment` has the entity of this graph as its only actor. This also holds for structures, internal and external, whose memberships are already written this way.

The intent lists the owners but not how to choose one. The rule to add: the owner is the entity whose sync reads the link again and whose events signal its changes. Memberships and employments follow person events, contributions follow document events. A responsibility triggers both a person and a structure event: its owner, the person, is a convention. The owner of links of later types, such as the ownership of equipment, stays open until these types are designed.

Responsibilities and contributions get the same check in their own changes.

*Alternative:* compare graphs with one another to find a link written twice. Rejected: links are blank nodes, so two copies have nothing in common to compare, and a link in the wrong graph once would be missed.

### 11. Proof that structures do not change

The expected Turtle files of structures are not modified. Existing tests only change where they call a renamed class or a new parameter, not in what they expect. The refactoring is done and checked before anything about people is added.

## Risks / Trade-offs

- [People who left stay published, with undated links] → Accepted for now and recorded in the intent: IKG ignores deletions of people, and a correction cannot be told from a departure until the history of memberships is available.
- [Once that history is there, a former doctoral student without documents stays excluded by an ended membership] → `PERS-01` is to be reviewed in the change that brings dates.
- [A first or last document changes the decision without any person event] → Only a full pass will see it, until documents are synced.
- [A change of the kind of a structure, without a change of its publication, does not reach its members] → Same limit as for structures: the next full pass applies it.
- [The list of position codes is copied from IKG] → An unknown code is left out and never blocks a person; the list is to be completed when IKG adds one.
- [The CERIF form of an ORCID follows the ranges assigned today] → An ORCID of a new range would be left out, with a warning in the logs. To be updated with the CERIF commit.
- [Renaming the reference class breaks institution modules that use it] → Stated in the proposal; `docs/rules.md` never shows it.
- [Part of the refactoring is only exercised by structures] → Kept to signatures, see decision 1.
