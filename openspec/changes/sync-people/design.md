# Design

## Context

See `proposal.md` for the motivation. What shapes the approach:

- `publish-people` gave the entity type to the sync, the full pass, the impact and the listener, but each still has one point that only knows structures: `Pipeline._convert` calls the conversion of structures, `neighbours_in_source` asks the source of the changed entity only, `decode` and the binding accept structure events only.
- The GraphQL schema has all that `PersonSource` needs. `memberships` and `employments` give the nodes; the dates and the position code are on the edges, in `membershipsConnection` and `employmentsConnection`.
- Most people in a knowledge graph are external: they come from the bylines of documents. Structures are all listed and then sorted out by the client, which would be a waste here.
- An institution may employ nearly all of its internal people. When it enters or leaves publication, they are all to be synced.
- Person messages have the same envelope as structure messages, with `uid` and `public_id` in `fields`. The `public_id` of an external person is null. The payload holds personal data.

## Goals / Non-Goals

**Goals:**
- No branch on the type of entity in the sync, the full pass, the impact or the handler.
- The same graphs of structures as before.

**Non-Goals:**
- Parallel syncs, or a cache of structures during a full pass.
- Preparing the sources for documents.

## Decisions

### 1. One interface for all sources

`StructuresSource` becomes `EntitySource`, with the same four methods, and is implemented by `GraphQLStructures` and `GraphQLPeople`. Paging, the check of the answer and the errors without values, now in `app/source/structures.py`, move to a base class shared by both. Each implementation keeps its queries and the reading of its rows.

*Alternative:* a generic source built from the declaration of the type. Rejected: the queries are the whole content of these classes, and differ in every field.

### 2. Reading people

| Method | Query on `people` |
|---|---|
| `list_uids` | internal people only, by page, sorted by `uid` |
| `read` | by `uid_IN`: fields, names, identifiers, both connections with the labels of their nodes |
| `find_uid` | by `public_id_EQ`; an external person is not a match |
| `find_referrers` | internal people with a membership or an employment whose target has the `uid`, by page |

- External people are left out by the API: `OR: [{ external_EQ: false }, { external_EQ: null }]`. A missing value means internal, as for structures, so that the person goes through the rules instead of being forgotten. The client checks again.
- The query asks for nothing that is not used: neither `validated`, nor `recorded_by`, nor `responsibilities`.

### 3. Referrers are asked of every source

`find_referrers` also receives the type of the target, since a `uid` is only unique within a type. `neighbours_in_source` asks each source in turn and goes on through external structures, wherever they come from: a person employed by an external institution that is part of a published one is a neighbour of the latter. The source of people answers nothing for a target that is not a structure, and the source of structures likewise. Nothing points to a person until documents exist.

`neighbours_in_store` already works by type: it only ignored people for want of a source.

*Alternative:* find the neighbours in the store in all cases. Rejected: a structure that enters publication is not mentioned in any graph yet.

### 4. Conversion by type

The pipeline chooses the conversion from the type of the public view, by a table in `app/mapping/`. It is not added to the declaration of the type, which belongs to the rules: `app/rules/` must not depend on `app/mapping/`.

### 5. Order and guard in the full pass

- Types are handled in the order of their rank, structures first, so that the links of a person never lead to a graph that is still to be written.
- All types are listed before the first sync. The pass stops there if a type that has no entity in the source has graphs in the store, or if nothing at all is listed while the store holds any graph, as today.

*Alternative:* stop only if every type is empty. Rejected: a source that loses its people only, after a change of schema or a failed load, would have them all unpublished.

### 6. No special path for large impacts

The people of an institution that enters or leaves publication are synced one by one, in the handling of the message. The queue waits meanwhile, which is acceptable: the event is rare, nobody waits for the result, and the consumer timeout of the queue is twelve hours. Only the change of publication has this effect, not each update of the institution.

An interrupted handling starts again from the beginning, and syncs them all. This is idempotent, and simpler than keeping track of progress.

*Alternative:* let the next full pass do it. Rejected: until then, graphs would link to an address that has no graph, which the control queries report as forbidden data.

### 7. One queue, one more binding

`event.people.person.*.*` is bound to the same queue. `decode` takes the type from the routing key. Binding is additive: an existing queue keeps its messages.

### 8. Check on real data

Fixtures stay synthetic. The last check is a dry run, then a real pass, on the local stack and the development store. Its output stays in the terminal or in ignored files, and no figure from it goes into versioned files.

## Risks / Trade-offs

- [People become public with the update alone, without any action of the institution] → Stated in the README: run a dry run first. To hold people back, an institution module calls `registry.disable("PERS-01")`: without a condition, nobody is published.
- [The full pass takes much longer, since each person gives several requests and their structures are read each time] → Accepted: one code path, and nobody waits. Measured in the last group of tasks; a cache would be a change of its own.
- [The control queries and the listing of graphs run on a much larger store, with a timeout of 30 seconds] → Measured on the development store. If one comes close, the query is to be rewritten, not the timeout raised blindly.
- [A first or last document changes the decision without a person event] → Known limitation until documents are synced: the full pass applies it.
- [A person who becomes external keeps their graph until the next full pass, since the event has no `public_id`] → The full pass then deletes it, since an external person is not a match for its address.
- [People who left the institution stay published] → Known limitation recorded in the intent.

## Migration Plan

1. Archive `publish-people`, then deploy this version.
2. Run `rebuild --dry-run` and read the decisions about people.
3. Start `listen`, which adds the binding, then run `rebuild`.

To go back to the earlier version: remove the binding of person events from the queue, otherwise the earlier listener would send them all to the dead-letter queue. The `rebuild` of that version then deletes the graphs of people, as graphs of a type that it does not sync.
