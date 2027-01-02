# Proposal

## Why

The store says who belongs to a structure and who is employed by it, but not who runs it. Responsibilities are now in the knowledge graph, in its GraphQL API and in its person events: they are the last links of people planned for the first version, before documents. See `docs/intents/init.md`, sections 5 and 11.

## What Changes

- Read the responsibilities of people from the GraphQL API, with their dates, their position and their own labels.
- Publish them in the graph of the person, as part of the public view. **From then on, the organizational responsibilities of published people are public by default**, past and future ones included, with their dates when they are known.
- Only accept the closed list of organizational codes of the intent (decision 22), tested on the generic code. A responsibility with any other code, access-control ones included, is left out as a whole. No institution module can publish one.
- Leave out a responsibility in a structure that is not published, like any other link. When a structure enters or leaves publication, also sync the people who hold a responsibility in it.
- Express a responsibility as a `Responsibility`, also typed as `Involvement`, with a position written inside it:
  - its code is the generic code, so that the same query works for every institution. The local code is not published;
  - its title is the responsibility's own labels if it has any, and those of the position otherwise. The two are never mixed, even across languages: "Directrice par intérim" must not stand next to "Director".
- Extend the search for forbidden data: a responsibility belongs to the graph of its holder, and has a code of the closed list.
- Update `README.md`, `docs/rules.md` and `docs/intents/init.md`. In the intent, two decisions change:
  - **positions of responsibilities are not shared objects any more.** CERIF defines `Position` as a datatype, and a shared position could not carry the title of a single responsibility;
  - **a responsibility has no address**, like a membership or an employment: nothing refers to it.

`PERS-01` does not change: holding a responsibility does not make a person public. The holder of a function may therefore be missing from the store, typically among administrative staff. An institution can decide otherwise by replacing the condition.

Accepted limits:

- The labels of a responsibility are free text that nobody checks before publication. An institution can leave them out with its own public view of people.
- IKG sends no event when the labels of a position change. Old and new titles coexist until the next full pass.
- The list of codes is copied from IKG, and has to be completed when IKG adds one.

Not in this change: documents, a condition based on responsibilities, the link between a responsibility and a membership or an employment, and a published list of positions.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `person-publication`: responsibilities are part of what is public about a person, with a closed list of codes, and are expressed in CERIF.
- `publication-rules`: a custom public view can present neither a membership nor an employment as a responsibility, nor the reverse.
- `entity-sync`: a structure that enters or leaves publication also reaches the people who hold a responsibility in it.
- `full-pass`: the search for forbidden data covers the ownership and the codes of responsibilities.

## Impact

- Code: `app/models/`, `app/source/people.py`, `app/rules/`, `app/mapping/`, `app/store/queries.py`, and their tests.
- Documentation: `README.md`, `docs/rules.md`, `docs/intents/init.md`.
- The GraphQL API must expose `responsibilities` on people. Its current schema does; the deployed image must include it.
- The CERIF vocabulary has no `Responsibility` class yet: the term is used as if it did, and is to be reviewed when euroCRIS decides ([CERIF-Core issue 40](https://github.com/EuroCRIS/CERIF-Core/issues/40)).
- The graphs of structures do not change. A full pass is needed after deployment, to add the responsibilities that no event signals.
- No new dependency or setting, and no new binding on the queue. No change to IKG or Apollo.
