# Proposal

## Why

Only structures are published today, and most of the code assumes it. People are the next entity type of the first version, and the most sensitive one. As with structures, deciding and converting are built and proven first, on fixtures, before any code that reads or writes people exists. See `docs/intents/init.md`, sections 5, 7 and 11.

## What Changes

- Make the code written for structures work by entity type: rules, evaluation, public addresses, sync, full pass and listener. What is published about structures does not change.
- Add the default rule for people, `PERS-01`: an internal person is published if they have at least one document, or if they belong to a published research unit and to no doctoral school.
- Add the public view of an internal person: name, public identifiers, memberships, employments. Only ORCID, IdRef, IdHAL and Scopus identifiers can enter it, whatever an institution module does.
- Add public addresses for people, built on their `public_id`.
- Add the conversion of a person to CERIF.
- Extend the search for forbidden data to people, and to links written in the graph of an entity that does not own them.
- Correct `docs/intents/init.md`, which is outdated on person events and on the rule for people, and does not say how the owner of a link is chosen.

**BREAKING** for institution modules that build references to structures by hand: the class that designates a structure is renamed. Modules that only use the default view are not affected.

Not in this change: reading people from GraphQL, their sync, full pass and listener; responsibilities; documents; the history of memberships and departures. No person is published yet.

## Capabilities

### New Capabilities

- `person-publication`: which people are published by default, what is made public about them, and how it is expressed in CERIF.

### Modified Capabilities

- `public-iris`: the address of an internal person uses its `public_id`.
- `publication-rules`: a link keeps its nature through a custom public view, and conditions only depend on the types that come before their own.
- `full-pass`: graphs of a type that the service does not sync are unknown graphs, and the search for forbidden data covers people and the ownership of links.

## Impact

- Code: `app/models/`, `app/rules/`, `app/mapping/`, `app/evaluation.py`, `app/pipeline.py`, `app/rebuild.py`, `app/impact.py`, `app/messaging/`, `app/store/queries.py`, and their tests.
- Documentation: `docs/rules.md`, `docs/intents/init.md`.
- No new dependency or setting. No effect on IKG, Apollo or crisalid-deployment.
