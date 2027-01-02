# Proposal

## Why

The rules, the public view and the CERIF conversion of people exist (change `publish-people`), but nothing reads people from the knowledge graph: the store holds none, and no query about them has an answer. This change plugs them in. See `docs/intents/init.md`, sections 5, 7 and 11.

## What Changes

- Read internal people from the GraphQL API, with their names, identifiers, memberships and employments.
- Sync people in the full pass, after structures. **From then on, people who pass `PERS-01` are published by default.**
- Consume person events in the listener, on the same queue.
- When a structure enters or leaves publication, sync the people linked to it, as is done for the structures that point to it. Without this, the graphs of people would keep links to structures that are not public any more.
- Protect people against an empty source on their own: if the source lists no person while the store holds some, the full pass stops, even if structures are listed.
- Update `README.md`, `docs/rules.md` and `docs/intents/init.md`.

No change to the rules, to what is public about a person, to the CERIF mapping or to the graphs of structures.

Not in this change: responsibilities, documents, people who leave the institution, and the command that syncs a single entity.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `entity-sync`: people are synced like structures, and a structure that enters or leaves publication also reaches the people linked to it.
- `full-pass`: people are listed and synced, after structures, and the guard against an empty source applies to each type.
- `event-listener`: person events are consumed.

## Impact

- Code: `app/source/`, `app/mapping/`, `app/pipeline.py`, `app/impact.py`, `app/rebuild.py`, `app/messaging/`, `app/cli.py`, and their tests.
- Documentation: `README.md`, `docs/rules.md`, `docs/intents/init.md`.
- The GraphQL API must expose `public_id` and `has_documents` on people. Its current schema does.
- The queue gets one more binding. The configuration of the broker in crisalid-deployment, if it declares the bindings, is to be updated there.
- No new dependency or setting. No change to IKG or Apollo.
- Depends on `publish-people`, which must be archived first.
