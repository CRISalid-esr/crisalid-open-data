# Design

## Context

`rules` and `mapping` exist and perform no I/O. This change adds the edges around them, following `docs/intents/init.md`, section 7. Motivation and scope are in `proposal.md`.

Checked during design, against a running stack:

- The GraphQL API gives everything `StructureSource` needs, and the graphs obtained through it are the same as those obtained by reading Neo4j directly.
- `organizationUnits` can be filtered by `uid_IN` and `public_id_EQ`, sorted by `uid`, and paged with `limit` and `offset`. An unknown `uid` gives an empty list, not an error.
- Positions and dates of links are only on `member_ofConnection` and `part_ofConnection` (`edges { node properties }`).
- The API key goes in the `x-api-key` header, and can be disabled on the server.

Not checked: Oxigraph itself. Its documentation gives `/query` (SPARQL Protocol) and `/store` (Graph Store Protocol). Task 3.3 checks the behaviour this design relies on.

## Goals / Non-Goals

**Goals:**
- A sync function that the listener will call unchanged.
- No deletion caused by a failure to read the source or the store.

**Non-Goals:**
- Speed. Entities are synced one after the other, with fresh reads. Revisit when documents arrive.
- Authentication to the store: it is on an internal network (intent, section 7).

## Decisions

### 1. Flow

```
rebuild --> list uids --> sync(uid) for each --> leftovers --> checks --> summary
                             |
                             v
   read entity + link targets, level by level     (source, I/O)
                             |
                             v
   RuleEngine.publish --> to_triples              (existing, no I/O)
                             |
              +--------------+---------------+
              v                              v
   replace shared graphs,              delete own graph
   then own graph                      if there is one
```

`app/pipeline.py` holds `sync(uid)`, which returns an outcome: decision, change (`entered`, `left`, `unchanged`, `missing`) and graphs written. `app/rebuild.py` holds the pass. `app/cli.py` only parses options and sets the exit status.

### 2. Loading what the decision depends on

`EvaluationContext.is_published` is synchronous and must do no I/O, so everything it may be asked about is loaded first: the entity, the targets of its links, their own targets, and so on, one `uid_IN` query per level, never reading the same `uid` twice. A default decision only needs the first level; the others serve institution rules that look at a parent, and external structures that refer to others.

Publication states are computed by the rules on this data, never looked up in the store. The result does not depend on the order of syncs.

- A target that no longer exists is not published.
- Asking about an entity that is not among those loaded raises an error, so the condition fails and the entity is refused.
- Conditions that depend on each other in a loop also raise an error, for the same result.

*Alternative:* load all structures once at the start of the pass. Faster, but a second code path, with data that ages during the pass.

### 3. External structures go through `is_published`

Today the engine keeps every link to an external structure as soon as a view is registered for that type. If the view then fails, the link leads to nothing. The engine will also ask `context.is_published("external-structure", uid)`, which the pipeline answers by evaluating the external structure like any other. `test_links_to_unpublished_structures_are_pruned` states the former behaviour and changes with it.

### 4. Which shared graphs to write

The external structures to write are those left in the public view and actually used by the triples: an ended inclusion stays in the view but gives no triple. The list is therefore taken from the converted graph, by reading back the IRIs found as objects with `PublicIris.parse`, and followed through external structures with a set of those already visited.

Shared graphs are written before the entity's own, so that a link never leads to a missing graph, even if a write fails in between.

### 5. Store interface

`RdfStore` is asynchronous: `replace_graph`, `delete_graph`, `has_graph`, `list_graphs`, `graphs_mentioning`, and `find_forbidden` for the checks. `graphs_mentioning(iri)` gives the other graphs that have the IRI as an object.

| Operation | HTTP implementation |
|---|---|
| replace | `PUT {STORE_GRAPH_URL}?graph=<iri>`, body in N-Triples |
| delete | `DELETE {STORE_GRAPH_URL}?graph=<iri>`; 404 counts as success |
| reads | `POST {STORE_QUERY_URL}`, results in SPARQL JSON |

Two addresses rather than one base, since each store has its own paths. SPARQL Update is not used. The SPARQL queries are shared by the HTTP and in-memory implementations (the latter over an `rdflib` dataset), so tests exercise the real queries.

Lists are read in one query. Truncation by a store that limits the number of results would hide leftovers, not delete anything.

### 6. Dry run

The dry-run store wraps the real one: reads go to the real store, writes stay in memory and hide the graphs they replace or delete. The second step of the pass then sees the store as it would be, and announces the right deletions. The settings of the store are therefore required for a dry run too.

By default a dry run prints one line per decision and per deletion. `--triples` adds the graphs, in TriG. On its own, the full output would bury the decisions.

*Alternative:* a dry-run store that knows nothing of the real one. It could not announce deletions.

### 7. Leftovers

The pass keeps the graphs it wrote, those it deleted, and the `uid`s that failed. Remaining graphs are handled by kind, read from their IRI. Those whose IRI cannot be read are deleted (decision 9).

1. **Entity graphs**: query the source by `public_id`. No result: delete. Otherwise: sync, unless that entity has already failed during the pass, in which case its graph is kept.
2. **Shared graphs**, once entity graphs are settled: keep those that an entity graph refers to, then those that a kept shared graph refers to, until nothing is added. Delete the others.

References are looked for in the store, not in the source as the intent suggests. The source would say that a unit refers to an institution even when the unit, or the link, is not published. After the first step, the store has the exact answer. The intent is amended accordingly.

### 8. Failures

| Failure | Effect |
|---|---|
| GraphQL error or invalid data for one entity | counted, graph kept, the pass goes on |
| Source or store unreachable, timeout, key refused | the pass stops, no leftover is removed |
| No internal structure in the source, named graphs in the store | same |

An unreachable service stops the pass because every following sync would wait for its own timeout. The next scheduled pass starts again. The last case is that of a graph being rebuilt from empty: an institution that really has nothing to publish any more has to clear its store by hand.

GraphQL errors are never logged in full, since Apollo returns stack traces.

The exit status is 1 if anything failed or if a check reports something, and 0 otherwise.

### 9. Unknown graphs are deleted

A graph whose IRI cannot be read back was written with another `PUBLIC_BASE_IRI`, or by something else. The store is dedicated to this service, so the pass deletes it: the store then holds what a rebuild from scratch would produce, and former addresses do not stay public after a change of base. Each deletion is logged as a warning, and a dry run announces it.

This happens with the other leftovers, so never after a pass that stopped early.

*Alternative:* report and keep them, which protects the data of someone else if the store address is wrong. Rejected: outdated graphs would stay public until an operator removes them.

### 10. Listing the source

Only `uid` and `external` are listed, sorted by `uid`, page by page. External structures are set aside in Python with the rule of the source model (a missing value means internal), not by a filter that could treat missing values differently.

Offsets may shift if a structure is deleted while pages are read. A structure skipped this way has a leftover graph, which step 2 checks and syncs.

### 11. Checks for forbidden data

`find_forbidden` runs one query per scenario of the specification and returns the graph and the name of the check, never the value found. Terms come from `app/mapping/cerif.py`, which stays the only place that declares them. The checks do not go through the rules or the conversion: they are there to catch a mistake in either.

### 12. Logs

`loguru` writes to standard output, one JSON object per line: time, level, message and fields (`entity_type`, `uid`, `change`, `condition`). In a dry run, standard output is for the report, and logs go to standard error. Logs hold the `uid` of internal structures: they are internal, like those of IKG.

### 13. Libraries

`httpx`, for its asynchronous client and the transport it provides for tests without a network. IKG uses `aiohttp`, which needs a local server or a third-party package for the same tests. `typer` as planned by the intent, and `pytest-asyncio` as in IKG.

### 14. Development store

`docker/docker-compose.yaml` runs Oxigraph at a fixed version, on `127.0.0.1` only, with a named volume. The file name matters: `.gitignore` excludes `docker-compose.yml`. The store may hold triples made from real data, which stay on the machine.

## Risks / Trade-offs

- [A structure that leaves publication during the pass, after a structure pointing to it was synced, leaves a dead link] → Reported by the checks and fixed by the next pass; the listener will handle it by re-syncing neighbours.
- [Once the listener exists, it may write a reference to a shared object between the check and the deletion of its graph] → Very short window, fixed by the next sync or pass. To be looked at again with the listener.
- [The same external structure is rewritten by each entity that refers to it] → Accepted: same content, and no state to keep between syncs.
- [One read per level and per structure] → Fine for structures. People and documents will need batches or concurrency.
- [A graph is kept when its entity cannot be read, even if it should no longer be public] → Accepted: the error status makes it visible, and deleting on failure would empty the endpoint at the first incident.
- [A wrong store address makes the pass delete the graphs of another application] → The README states that the store must be dedicated to this service, and recommends a dry run before the first pass on a store.

## Migration Plan

Nothing is deployed yet. To go back, stop running the command and clear the store: it holds nothing that cannot be computed again.
