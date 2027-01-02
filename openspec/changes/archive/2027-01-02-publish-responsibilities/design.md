# Design

## Context

See `proposal.md` for the motivation. What shapes the approach:

- A responsibility is a node in the source, not an edge with properties. GraphQL gives its organisation and its position as lists, which IKG keeps to exactly one item.
- IKG only defines responsibilities between internal people and internal structures.
- Links to structures are already generic: a type declares them, loading follows them, and the core prunes them by their `target`.
- A change of a responsibility sends a person event, which the listener already consumes.
- CERIF has no `Responsibility`. `Position` is a datatype, with a title and a code.

## Goals / Non-Goals

**Goals:**
- A responsibility is one more link of a person: no new entity type, and no change to the engine, the pipeline, the full pass or the listener.
- Access-control positions are refused by the public model, not by a rule.

**Non-Goals:**
- A setting for the list of codes. An institution can publish fewer of them with its own view.
- Checking that the title or the dates given by an institution module are those of the source. This is not done for employments either.

## Decisions

### 1. The position is embedded

The intent made positions shared objects, each with a graph. They are written inside the responsibility instead, as employment positions are:

- a responsibility's own labels replace those of its position, which a shared position cannot express;
- CERIF makes `Position` a datatype, not an entity;
- a shared position would need a source that the full pass must not list, and links with two targets, which pruning does not support.

*Cost:* titles are copied. After a change of labels in IKG, which sends no event, old and new ones coexist until the next full pass.

### 2. Models

| Model | Fields |
|---|---|
| Source responsibility | `target` (labelled structure), `position` (generic code, labels), own labels, dates |
| `PublicResponsibility` | `target`, `code` (required), `titles`, dates |

- The list of codes is an enumeration, `ResponsibilityCode`, next to `PositionCode` in `app/models/public/person.py`. The 14 codes are those of decision 22 of the intent. Being in the public model, it also binds institution modules.
- The code is required: an employment without a position still says something, a responsibility without one does not.
- The source model does not read the `uid`, the `source`, the local code or the `category`. The generic code is what is tested, and what is not read cannot leak.

### 3. Default view

The view keeps the responsibilities whose code is in the list and whose structure has a public reference. Titles are the responsibility's own labels that are not blank or, if there are none, those of the position. Choosing one set as a whole avoids contradictions between languages.

`PERS-01` is not touched.

### 4. Link declaration

`responsibilities` is added to the links of the person type, fed by the source field of the same name only. Loading, pruning and the nature of links follow without other code.

The structures of responsibilities that are left out, such as access-control ones, are loaded too. This costs a read and publishes nothing.

### 5. Reading from GraphQL

`responsibilities` is added to the query that reads people. An organisation or a position that is missing or repeated is invalid data: the sync of this person fails and the store is not modified, as for any other invalid data. Guessing would risk publishing a wrong fact.

`find_referrers` also looks for the people who have a responsibility in the structure.

### 6. Conversion

| Source | CERIF |
|---|---|
| Responsibility | Blank node typed `Responsibility` and `Involvement`, with `Activity#hasActor`, `Involvement#involvesActorIn` and `Activity#dateRange` |
| Generic code | `Involvement#position` → `Position#code` |
| Labels | `Position#title`, with their languages |

- `Involvement` is written explicitly, since no store is expected to infer it.
- The shared helper for positions gets optional titles. Nothing changes for memberships and employments.
- `MAPPING_VERSION` does not change: a public view without responsibilities gives the same triples as before.

*Alternative:* an address built on the `uid`, as the intent planned. Rejected: nothing refers to a responsibility, and the address would have no graph.

### 7. A term that CERIF does not define

The tests compare the terms in use with those of the recorded commit. `Responsibility` goes into a separate set of provisional terms, in `app/mapping/cerif.py`. The tests check that:

- every other term exists in the recorded commit, so that a typo is still found;
- no provisional term exists in it. When CERIF gains the class, updating the commit makes this test fail, and the use of the term is reviewed.

### 8. Search for forbidden data

- The ownership check also covers `Responsibility`.
- A new check reports a `Responsibility` with a position code outside the list, or without any. It looks at responsibilities only: supervision types and employment positions have codes of their own.

Both are in place before the source reads any responsibility.

## Risks / Trade-offs

- [Own labels are free text that nobody checks] → Accepted. `docs/rules.md` shows a view that only keeps the labels of positions.
- [Some holders are missing, mostly administrative staff] → Chosen: `PERS-01` stays cautious. `docs/rules.md` shows a condition that also accepts holders of chosen codes.
- [Titles are stale after a change of labels] → The next full pass corrects them.
- [euroCRIS may define `Responsibility` differently, or not at all] → The term is in one module, and a test signals its arrival.
- [The list of codes is copied from IKG] → An unknown code is left out and never blocks a person.

## Migration Plan

1. Check that the deployed Apollo image exposes `responsibilities`. Otherwise every read of a person fails; the store is then left as it is.
2. Run `rebuild --dry-run --triples` and read the responsibilities, free-text labels in particular.
3. Deploy, then run `rebuild`.

To go back, deploy the previous version and run `rebuild`: the graphs of people are rewritten without responsibilities.
