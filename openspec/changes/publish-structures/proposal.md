# Proposal

## Why

The service must publish only what an institution has decided to publish, expressed in CERIF. Structures depend on no other entity type, so they are the right place to build and prove the two parts that carry the risk, deciding and converting, before any network code exists. See `docs/intents/init.md`, sections 5, 7 and 11.

## What Changes

- Set up the Python project: dependencies, settings, pylint and pytest configuration.
- Add a rule engine: conditions with stable identifiers, default rules that an institution module can replace, disable or extend, deny by default, and a decision that names the first failing condition.
- Add the default rule for structures: every internal structure is published, except support units.
- Add the public view of a structure: names, types, public identifiers, links to other structures. Local identifiers can never enter it.
- Add public IRIs, built in one place, from an identifier fixed per kind of object.
- Add the conversion of a structure's public view to CERIF triples, with one documented exception: the type of a structure, for which CERIF has no term, is given by `dcterms:type`.
- Add tests on synthetic fixtures, comparing triples with expected Turtle files.

Not in this change: reading GraphQL, writing to a triple store, RabbitMQ, the command line, people and documents. Nothing is published yet.

## Capabilities

### New Capabilities

- `publication-rules`: how the decision to publish an entity is made, overridden by an institution, and explained.
- `public-iris`: how the public address of an object is built, and what must never appear in it.
- `structure-publication`: which structures are published by default, what their public view holds, and how it is expressed in CERIF.

### Modified Capabilities

None.

## Impact

- New code in `app/` (`models/`, `rules/`, `mapping/`, `settings/`) and in `tests/`. There is no existing code to change.
- New dependencies: `rdflib`, `pydantic`, `pydantic-settings`, `loguru`; `pytest` and `pylint` for development.
- No effect on IKG, Apollo or crisalid-deployment. The missing GraphQL fields listed in section 8 of the intent do not block this change.
