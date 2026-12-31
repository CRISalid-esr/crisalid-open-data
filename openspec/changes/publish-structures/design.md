# Design

## Context

The repository holds no code yet. This change creates the two layers that perform no I/O, `rules` and `mapping`, and the models that travel between them. The architecture is that of `docs/intents/init.md`, section 7.

Constraints that come from the source model:

- A supervising body is often an external institution, so external structures must be convertible from this change on.
- `PART_OF` and `MEMBER_OF` links may have dates, and may lack them.
- ROR, ISNI and Wikidata identifiers may be stored without their URL form, which conversion then builds.
- The language of a literal is not guaranteed to be a valid language tag.

CERIF terms come from `core.ttl` of CERIF-Core, commit `84fa31216d1eb6eddf0241a2a1f85b4cc2ba97c6`, namespace `https://w3id.org/cerif2/`.

## Goals / Non-Goals

**Goals:**
- Contracts (source model, decision, public view, triples) that later layers and entity types reuse unchanged.
- Privacy guarantees held by types and by the core, not by the care taken in writing rules.

**Non-Goals:**
- Reading GraphQL. The source models describe what the pipeline will need; the GraphQL query comes with the source layer.
- The `rules list` command. This change provides the list it will print.

## Decisions

### 1. Flow

```
StructureSource --> evaluate() --> Decision
      |                              | publish
      |                              v
      +--------> build view --> PublicStructure --> prune links --> to_triples() --> rdflib.Graph
                 (overridable)                      (core)
```

`app/rules/engine.py` holds the core steps: evaluation, view building and link pruning. Pruning runs after the view, so an institution's view cannot reintroduce a forbidden link.

### 2. Two families of models

`app/models/source/` describes what is read; `app/models/public/` describes what may be published. `PublicStructure` has no `uid` field, forbids extra fields, and types its identifiers with an enumeration that has no `local` member. A leak is then a validation error, which means "not published", and not a matter of review.

A link target is a `StructureRef`: its kind (internal or external) and the one identifier that this kind uses in IRIs. It is built by a single function from the source, which never carries the `uid` of an internal structure any further.

*Alternative:* one model with fields marked private. Rejected: forgetting a mark would publish the field.

### 3. Rule registry

Conditions are registered with a decorator, `@condition("structure", "STRUCT-01")`, on an explicit registry object, not a module-level global, so that tests can build isolated sets. `load_rules(settings)` loads the defaults unless `RULES_USE_DEFAULTS=false`, then imports `RULES_MODULE` and calls its `register(registry)` function.

- Default identifiers match `[A-Z]+-\d{2}`; institution ones match `[A-Z0-9]+-[A-Z]+-\d{2}`.
- Reserved identifiers start with `CORE-`: `CORE-NO-RULE`, `CORE-NO-PUBLIC-ID`, `CORE-INVALID-VIEW`.
- French wordings are in `app/rules/wordings.fr.yaml`, keyed by identifier. An institution's module may give its own; one that is missing is listed as such, not refused.

### 4. The default condition

`STRUCT-01` reads the specific labels given by the GraphQL `types` field, since `generic_type` is `unit` for research and support units alike. It accepts every kind known today, listed one by one, so that a new kind of unit is unpublished until someone decides.

External structures are not submitted to it: they are shared objects, published because a published entity refers to them.

### 5. IRIs

`app/mapping/iris.py` is the only place that builds or parses them. Structures have two kinds: `structure` (by `public_id`) and `external-structure` (by `uid`).

The separate kind is needed to read an IRI back: the full pass must know which GraphQL field to filter on, and guessing from the shape of the identifier would be a hidden fallback.

*Drawback:* the word "external" is visible in public addresses.

### 6. Expressing links

| Source | CERIF |
|---|---|
| `PART_OF`, without end date | `Organisation_Unit#isPartOf`; a start date is not published |
| `PART_OF`, with an end date | nothing |
| `MEMBER_OF` | `Membership`: `Activity#hasActor` the member, `Involvement#involvesActorIn` the target, `Activity#dateRange`, `Involvement#position` with a `Position#code` |

Using `Membership` between structures extends decision 16 of the intent, which is about people. The alternative, a plain `Involvement`, would respect the letter of the CERIF documentation but lose the meaning of the link.

`isPartOf` cannot carry dates, so an ended inclusion written with it would state something no longer true. The test is the presence of an end date, not a comparison with today's, which keeps the output independent of the current date.

*Alternative:* a dated `Involvement` between the two structures. CERIF allows it, but it means taking part in something, not being a component of it, and anyone querying `isPartOf` would miss those links.

Memberships, positions, date ranges and identifiers are blank nodes, as the intent provides. Dates are written as `xsd:date`. The inclusive flags of `Date_Range` are left out: IKG does not say whether the dates of these links are inclusive.

### 7. Identifiers without a CERIF class

CERIF describes `Local_Agent_Identifier` as also covering national identifiers, but has no property for the scheme. The scheme is therefore written as a prefix of the value (`uai:`, `rnsr:`, `idref:`, `siren:`, `siret:`, `scopus:`). To be raised with euroCRIS. Leaving them out would lose the RNSR number, a key identifier of French research units.

### 8. Structure types

CERIF Core has no term to tell a research unit from a team, and without one nobody could query "all research units". This is the one exception to the CERIF-only principle of the intent. It is to be raised with euroCRIS, and replaced if CERIF gains a term.

`dcterms:type` is meant for resources, not literals, so the values are IRIs. Two lists are kept apart, since `team` is a kind and `TEAM` a national type:

- `structure-type`: `institution`, `institution_subdivision`, `doctoral_school`, `research_unit`, `support_unit`, `administrative_unit`, `teaching_unit`, `unit_subdivision`, `team`.
- `national-structure-type`: the national codes known to IKG (`UMR`, `UFR`, `ED`...).

The IRIs belong to the namespace `https://crisalid.org/ns/`, on a domain owned by CRISalid, so that the same query works on every institution's endpoint. The namespace is a constant and not a setting: an institution that changed it would lose that benefit. These IRIs name terms, not entities: they have no named graph, and are not read back by the full pass. Their meaning is documented; publishing a description at these addresses is left for later, outside this repository.

*Alternatives:* IRIs built from `PUBLIC_BASE_IRI`, which would differ from one institution to another; a literal, which goes against the definition of `dcterms:type`; subclasses of `Organisation_Unit`, which would extend the CERIF model itself.

### 9. What is dropped

Local types, HAL collections and website addresses are left out of the view for now.

### 10. Mapping version and checks

`app/mapping/cerif.py` declares the terms used, the CERIF-Core commit and a mapping version. The CERIF-Core repository has no licence file, so its ontology is not copied here: a test compares the terms used with a list of term names recorded for that commit.

Mapping tests compare graphs with `rdflib.compare.isomorphic`, since blank nodes have no stable names.

## Risks / Trade-offs

- [A structure whose parent is not published appears without a parent] → Accepted: attaching it to a more distant ancestor would state a link the source does not hold. With the default rule, this only concerns structures whose parent is of an unknown kind or has no `public_id`; it matters mostly for institutions that exclude some structures.
- [Past inclusions are not published, and one with a future end date disappears early] → Accepted: better to leave out an inclusion than to state one that has ended. The lack of dates on `isPartOf` can be raised with euroCRIS.
- [CERIF is still changing] → Terms are in one module, tied to a commit; a test fails if a term is not in the recorded list.
- [Type IRIs must never change once published, and nothing answers at these addresses yet] → `/ns/` is kept apart from the pages of the website; an IRI works as an identifier in queries without being resolvable.
- [`Local_Agent_Identifier` prefixes are our own convention] → Covered by the mapping version, and changed in one place.
- [The source model may not match GraphQL exactly] → It only holds fields that the Apollo schema exposes: `types`, `public_id`, `external`, labels, identifiers, `member_of`, `part_of`.
- [An institution module is arbitrary code] → It is trusted, as deployed by the institution. The core protects against mistakes, not malice.
