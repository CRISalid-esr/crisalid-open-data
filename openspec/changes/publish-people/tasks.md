# Tasks

Expected Turtle files of structures must not change in groups 1 to 3. Fixtures are synthetic, and the only ORCID used is the public example `0000-0002-1825-0097`.

## 1. References and rules by entity type

- [ ] 1.1 Move the base models and `PublicLiteral` to modules shared by all types, and rename `StructureRef` and `StructureScope` to `EntityRef` and `EntityKind`, without the kind `person`; verify that the existing tests pass with only their imports and names changed
- [ ] 1.2 Add the declaration of an entity type (design decision 2) and make the registry and the engine use it, with structures and external structures declared; verify that the existing tests of the rules pass, and that a custom view can still move a structure link from one field to the other
- [ ] 1.3 Make the evaluation load and decide entities by type and `uid`, with sources given by type and a context that refuses later types; verify with the existing tests, and with a test type for the same `uid` in two types and for a question about a later type

## 2. Sync, full pass and listener by entity type

- [ ] 2.1 Give the entity type to `Pipeline.sync` and `Pipeline.remove`, to `Outcome` and to the log lines; verify that the existing tests pass with only their calls changed
- [ ] 2.2 Key the full pass by type and `uid`, loop over the types that have a source, and count per type; verify with the existing tests, including the text of the summary and of the dry run
- [ ] 2.3 Give the entity type to `Signal`, to the handler and to the neighbours of `app/impact.py`, and make the latter follow shared objects only; verify with the existing tests, and check that the bindings of the queue are the same

## 3. Shared conversion helpers

- [ ] 3.1 Move the helpers for texts, identifiers, dates and involvements out of `app/mapping/structures.py`, with a clean-up per identifier scheme; verify that `git diff dev-main -- tests/expected` is empty and that the mapping tests pass
- [ ] 3.2 Run `APP_ENV=TEST pytest` and `pylint --rcfile=.pylintrc app/`; verify that both succeed before anything about people is added

## 4. Models and addresses of people

- [ ] 4.1 Add the source model of a person: `uid`, `public_id`, `external`, display name, structured names, identifiers, `has_documents`, memberships and employments with optional dates, and the labels of their targets; verify that a synthetic fixture loads, and that a missing `has_documents` is an error
- [ ] 4.2 Add `PublicPerson`, its identifier types and its position codes; verify with tests that `eppn`, `local`, `oscar` and `ror` identifiers, a `uid`, an extra field, an unknown position, a blank name and a link to a person are refused
- [ ] 4.3 Add the kind `person` to references and addresses; verify with tests for the address, the round trip, a `public_id` that is missing or not a UUID, and an external person
- [ ] 4.4 Make the full pass delete graphs of a type without a source as unknown, and check that `impact.py` ignores them; verify with a test for each, on a graph at the address of a person

## 5. Rules for people

- [ ] 5.1 Declare the type `person`, refuse external people with `CORE-EXTERNAL`, and prune memberships and employments separately; verify with a custom view that turns a membership into an employment, one that adds an `eppn`, and one that keeps an unpublished target
- [ ] 5.2 Implement `PERS-01` and its French wording; verify with one fixture per scenario of the specification, plus a doctoral school that is not published, one that carries two known labels, and an ended membership
- [ ] 5.3 Implement the default public view of a person; verify with fixtures for one, several and no structured name, a missing display name, each type of identifier, and each group of position codes
- [ ] 5.4 Document people in `docs/rules.md`: the default condition, what a condition receives, the order of types, the public view, the position codes left out and how to publish them, and `CORE-EXTERNAL`; verify by loading a documented example in a test

## 6. Conversion of people to CERIF

- [ ] 6.1 Declare the CERIF terms for people; verify that they are in the list recorded for the pinned commit, and that both conversions together use every declared term
- [ ] 6.2 Convert the name and the identifiers; verify against expected Turtle files, including invalid languages, an ORCID as a bare value and as a URL, and a malformed one
- [ ] 6.3 Convert memberships and employments; verify against expected Turtle files: with and without dates, with and without a position, an external employer, and two identical links
- [ ] 6.4 Extend the search for forbidden data to people; verify with tests for an address that is not a UUID, the prefixes `eppn:` and `local:`, and each prefix accepted for people
- [ ] 6.5 Add the check on the owner of memberships and employments (design decision 10) to the search for forbidden data; verify with tests for an actor that is another entity, a missing actor, two actors, and for the valid graphs of a person, of a structure and of an external structure

## 7. Integration checks

- [ ] 7.1 Test the whole chain, from source fixtures to triples, on the synthetic institution completed with people: with a document, without one in a research unit, in a unit and a doctoral school, and employed by the external institution; verify the published graphs against expected Turtle files, and that an institution module that excludes a unit also removes the links to it and the people published only through it
- [ ] 7.2 Test on that same set that no `uid` of an internal person or structure, and no `eppn`, `local` or `oscar` value, appears in any triple, that no graph of a structure mentions a person, and that the search for forbidden data finds nothing
- [ ] 7.3 Correct `docs/intents/init.md`; verify that it agrees with the specifications on each point:
  - section 4: person events say `updated` for any stored change; dates of memberships and employments are received by IKG but not stored
  - decision 15: the new `PERS-01`; decision 20: IdHAL
  - new decisions: closed lists of identifiers and position codes, closed list of organizational responsibility codes tested on the generic code, name of a person, `Responsibility` used as if CERIF defined it and also typed as `Involvement`
  - decision 3 and section 7, "Named graphs and link ownership": the owner of a link is the entity whose sync reads it again and whose events signal its changes, responsibilities being attached to the person by convention; a row for the links of later types, ownership of equipment included, marked as open
  - section 7: an address row for responsibility positions, `responsibility-position/{code}`, percent-encoded, with a note that a local position code is not a local identifier in the sense of section 6
  - section 8: what people needed from IKG and GraphQL is done; documents still need `to_be_deleted`
  - section 10: remove the proposals now decided; known limitations of the risks in `design.md`
- [ ] 7.4 Run `APP_ENV=TEST pytest` and `pylint --rcfile=.pylintrc app/`; verify that both succeed
