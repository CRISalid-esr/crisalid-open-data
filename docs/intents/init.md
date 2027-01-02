# CRISalid open data - intent document

## 1. Intent

The CRISalid institutional knowledge graph is only reachable by internal applications. We want to publish its public subset as linked data, queryable by anyone through a public SPARQL endpoint, expressed in CERIF.

Expected outcome: a public, read-only triple store, kept in sync continuously, containing only what an institution has explicitly decided to publish.

## 2. Scope

**In scope**
- A Python service that feeds an RDF triple store from the existing graph.
- Conversion to CERIF.
- Publication rules: a default set shipped with the service, which each institution can override in whole or in part.
- Public read-only exposure.
- The container image of the service, and its publication on Docker Hub.
- A small `docker/` directory with a Docker Compose file running a triple store, for development only.
- Entity types of the first version: structures, people, documents, and their links (memberships, employments, responsibilities, contributions).
- Entity types of the target, not in the first version: projects, equipment, events, awards, editorial activities. The design must leave room for them.

**Out of scope**
- Any change made by this service to IKG, Neo4j or the GraphQL API. The public identifier it relies on is added to IKG and to the GraphQL API as separate work (see sections 4 and 8).
- Public write access.
- A browsing UI for end users.
- A downloadable full export: deferred to a later version. It would add no data, since everything can already be retrieved through the endpoint. When it comes, it will be an answer produced by the triple store on demand, behind the proxy, not a file generated in advance.
- The deployment configuration (containers, queues, reverse proxy), which belongs to the crisalid-deployment repository.

## 3. Users

- **External reusers** (researchers, aggregators, other institutions): query with SPARQL.
- **Institution administrator**: overrides the default rules where needed, runs a dry run, asks why a given entity is or is not published.

## 4. Existing system

- IKG (Python middleware) maintains a Neo4j graph and publishes events on the RabbitMQ `graph` exchange: topic exchange, at-least-once delivery.
- Routing keys: `event.structures.structure.<action>.<mode>`, `event.people.person.<action>.<mode>`, `event.documents.document.<action>.<mode>`; actions are `created`, `updated`, `deleted`, `unchanged`; modes are `interactive` and `batch`. Every event is wrapped in a `type` / `event` / `fields` envelope.
- The mode says where a message comes from. `interactive`: it follows the action of a user in an application, who is waiting to see the result. `batch`: it comes from an automatic process started by the system, with nobody waiting. This service treats both the same way: nobody sits in front of the SPARQL endpoint.
- Message catalog: https://crisalid-esr.github.io/crisalid-deployment/map/message_catalog.html
- An Apollo GraphQL API exposes the current state of the graph.
- The Neo4j model is close to CERIF but not identical, and does not use neosemantics.
- Target vocabulary: throughout this document, CERIF means the version currently being developed by euroCRIS, spread over several repositories, including https://github.com/EuroCRIS/CERIF-Core, https://github.com/EuroCRIS/CERIF-ScholarlyPublicationsModule and https://github.com/EuroCRIS/CERIF-InstrumentsModule. It does **not** mean the older CERIF of https://github.com/EuroCRIS/CERIF-DataModel.
- The CRISalid stack runs in containers (Docker Compose or Kubernetes). It is deployed from the crisalid-deployment repository, not from the repositories of its components (see section 7, "Deployment and development environment").
- The source model and its events are described in the `AGENTS.md` of crisalid-ikg (sections "Graph model" and "Internal event / signal system").
- The Neo4j model itself can be read in the crisalid-ikg repository: Cypher queries in `app/graph/neo4j/queries/` (one `.cypher` file per query), Cypher constraints and indexes in `app/graph/neo4j/neo4j_setup.py`, Pydantic models in `app/models/`.
- Public identifiers, implemented in IKG (`docs/intents/public-identifiers.md` of crisalid-ikg): the institution's own agents, that is internal persons and internal organisation units, get a `public_id`, an opaque UUID generated once and never changed, distinct from their `uid`. It is exposed by the GraphQL API and carried in the `fields` of person and structure events, `deleted` ones included. No other object has one. External structures, documents, authority organisations, journals and concepts are designated by their `uid`; external persons and responsibilities are not designated at all (see decisions 14 and 24).
- Responsibilities have no event of their own. When one is created, updated or deleted, IKG sends both a person event and a structure event, in interactive mode. Both payloads list past, current and future responsibilities.
- A structure received from the directory always gives a `created` or `updated` event, even when nothing changed: `unchanged` is only sent by the command line of IKG. IKG never deletes a structure: a `deleted` event is only sent by that command line, about a structure that is still in the graph. External structures give events too, with a null `public_id` and nothing that says they are external.
- No event is sent when a responsibility starts or ends by the passing of time; assume the same for every dated link (memberships, employments). By default this does not matter: a dated fact is published with its dates and stays true whatever the current date (see decision 11). Dates are optional in the source: a link without dates is published without dates.
- A document absorbed by a merge is not deleted in IKG: it stays in the graph with `to_be_deleted = true` and a `TO_BE_MERGED_INTO` edge to the surviving document. IKG sends a `deleted` event for it, since it has no source record left.
- External persons (`external: True`) carry no membership or employment. Their affiliations appear only on contributions, as affiliation statements: `(:Contribution)-[:HAS_AFFILIATION_STATEMENT]->(:AuthorityOrganization)`.
- External persons are not stable: IKG can merge two of them at any time, which deletes one and moves its contributions, with no event for the other documents concerned. They may have no identifier of their own; identifiers are also found on the source persons they are recorded by (`recorded_by` in GraphQL).
- IKG sends a person `updated` event whenever the stored person changes: names, identifiers, memberships, employments with their position. It sends `unchanged` otherwise, even if the received data differs from what is stored. This is the case of the dates of memberships and employments: IKG receives them but does not store them yet, although the GraphQL schema has them.
- For later versions: in the source graph, parts, project contributions, fundings and applications belong to one top-level project and are rewritten or deleted with it.

## 5. Decisions already made

1. **The message is only a signal.** State is always re-read from GraphQL: a document event holds nothing beyond uid, identifiers and titles, so events cannot be converted directly.
2. **One named graph per entity, replaced as a whole.** On each signal, all triples of the entity are recomputed and its graph is overwritten. No diff is ever computed. This only holds if every triple belongs to exactly one entity graph (see 3).
3. **Every dependent object is attached to exactly one entity and written once, in that entity's graph**: contributions in the document graph; memberships, employments and responsibilities in the person graph; parent links in the child structure graph. No inverse triples. Entity types added later follow the same rule. The owner of a link is the entity whose sync reads the link again and whose events signal its changes: memberships and employments follow person events, contributions follow document events. A responsibility triggers both a person and a structure event: it is attached to the person by convention.
4. **Shared objects get a named graph of their own.** Objects referred to by several entities and with no event of their own (journals, concepts, external organisations) cannot be attached to a single entity. Each has its own graph, rewritten by the sync of any entity that refers to it, and removed by the full pass once nothing refers to it. A shared object is published when a published entity refers to it, through a public view like any other.
5. **When an entity enters or leaves publication**, every entity pointing to it is re-synced as a whole. If the entity still exists, neighbours come from GraphQL; if it was deleted, from the store (graphs mentioning its IRI). A shared object has no sync of its own: when one points to the entity, the entities that point to it are synced instead.
6. **Rules are Python code**: one function per condition, each with a stable identifier and a description. An entity is published only if all conditions for its type pass.
7. **Default rules, overridable by identifier.** The service ships a cautious default rule set, which applies as is when no institution module is given. An institution module can replace a default condition (same identifier), disable one, add its own (identifiers with an institution prefix), replace a public view, or discard the defaults altogether. The core guarantees cannot be overridden: deny by default, no link to an unpublished entity, conversion limited to the public view, an affiliation statement never turned into a membership or an employment.
8. **Rules produce a public view** of the entity. Conversion only ever receives that view, never the full entity.
9. **The triple store is behind an interface.** Any store speaking SPARQL 1.1 Protocol and Graph Store Protocol should fit. Oxigraph is the store for the first deployment, not a dependency of the design.
10. **Two entry points, one code path**: a long-running listener (`listen`) and a full pass (`rebuild`, run on a schedule). Both call the same sync function.
11. **The graph is a graph of facts, and dated facts are published with their dates.** A membership from 2020 to 2023 stays true whatever the current date: by default no rule depends on today's date, and nothing has to be recomputed as time passes. The full pass is therefore a safety net and an operations tool, not a clock: it applies a change of rules to the whole graph, catches lost messages and removes leftover graphs. An institution may still add a rule that depends on the current date, for example to stop publishing people who have left: the date is available to its conditions, and such a rule only takes effect at the next full pass, since the passing of time emits no event.
12. **Public IRIs use `public_id` for internal agents and `uid` for the other objects that have an IRI**: `{PUBLIC_BASE_IRI}/{entity_type}/{id}`, where `PUBLIC_BASE_IRI` is an environment variable. The named graph of an entity has the same IRI as the entity. Which identifier is used is fixed per kind of object, by a table, never by fallback (see section 7, "IRIs"). The `uid` of an internal person or structure embeds a local identifier and never appears in an IRI: an internal agent without `public_id` is not published under its `uid`. External persons have no IRI (see decision 14).
13. **An affiliation statement is never a membership or an employment.** This is conceptual, and a pillar of CERIF. A membership or an employment is asserted by the institution, on its own authority, about its own people. An affiliation statement is a probable affiliation deduced from the byline of a document: an observation about what a document says, not a claim about someone's career. Conversion keeps the two apart and never turns one into the other. The two are kept side by side, for internal persons as well: neither is resolved into the other. They are not necessarily different, and not necessarily identical either. For external persons the institution is not the reference source, and the world does not rely on it to describe them: what matters is their identifiers, which link them to those who do describe them. Whatever else is known about them may be published, but as affiliation statements only.
14. **A contributor who is not published is described inside the document's graph.** A contribution points to the IRI of its contributor when that person is published. Otherwise the contributor is a blank node in the document's graph, with a name and public identifiers only (ORCID, IdRef, IdHAL). This applies to every external person, who never has an IRI or a named graph, and to internal persons excluded by the rules. The list of authors is therefore always complete. An institution that must hide a contributor replaces the public view of documents.
15. **Default publication rules.**
    - Structures: every internal structure of a known kind is published. A kind added later in IKG is not published until it is added to the rule.
    - People (`PERS-01`): an internal person is published if they have at least one document, **or** if they belong to a published research unit and to no doctoral school. This is a single condition, since all the conditions of a type must pass. Documents are those of the source graph, without the duplicates awaiting removal, and not the published ones, which would make people and documents depend on each other. A doctoral school counts whether it is published or not. Dates are ignored.
16. **A person's membership of a structure is a CERIF `Membership`.** The CERIF documentation restricts the target of a `Membership` to a `Group`, which excludes organisation units. We consider this a mistake, to be reported to euroCRIS; the restriction is not expressed in the RDF of CERIF-Core. The membership of a structure in another (supervision) is also a `Membership`, with the supervision type as the code of its position.
17. **External structures have an address of their own.** They are shared objects, published only when a published entity refers to them: typically the other supervising bodies of research units. Unlike external persons, they are stable, and their `uid` comes from public identifiers (UAI, ROR). Their IRI uses a kind of its own, `external-structure`, so that it can be read back without guessing.
18. **Inclusion of a structure in another is `isPartOf`, without dates**, since this CERIF property cannot carry any. An inclusion that has an end date is not published.
19. **One exception to CERIF: `dcterms:type` for the type of a structure.** CERIF has no term to tell a research unit from a team. The values are IRIs, in two lists: the kind of structure and the national type, such as `https://crisalid.org/ns/national-structure-type/UFR`. The namespace `https://crisalid.org/ns/` is shared by all institutions and is not configurable: once published, these IRIs must not change. To be raised with euroCRIS, and replaced if CERIF gains a term.
20. **Identifiers without a CERIF class** (RNSR, UAI, IdRef, IdHAL, SIREN, SIRET, Scopus) are written as `Local_Agent_Identifier`, with the scheme as a prefix of the value, such as `uai:`. To be raised with euroCRIS.
21. **What is published about people comes from closed lists.** Identifiers: ORCID, IdRef, IdHAL (`idhals` and `idhali`) and Scopus, never `eppn`, `local` or `oscar`. Positions of employments: the codes known to IKG. By default, those that describe a type of contract or an internship (`CDD`, `CDDA`, `CDDB`, `CDDC`, `Stag`) are left out, which an institution can change. An unknown code is left out and never blocks a person.
22. **Only organizational responsibilities are published**, from a closed list of codes: `P00`, `P10`, `P50`, `P51`, `P70`, `P71`, `D30`, `D35`, `J60`, `F10`, `J61`, `R00`, `R40`, `H40`. The generic code of a position is what is tested and published, never its local code. Access-control positions are not in the list, and no institution module can publish one. Past and future responsibilities are published too. Holding a responsibility does not make a person public by default.
23. **A person has one name**: the display name and, if the source gives exactly one structured name, the first and family names. With several structured names, nothing tells which one is current, and a former name must not be published: only the display name is. Name variants are never published, and a person without a usable name is not published.
24. **A responsibility is a `Responsibility`, used as if CERIF defined it**, with a `Position` (title and code) written inside it: CERIF makes `Position` a datatype, and a shared one could not carry the title of a single responsibility. The title is the responsibility's own labels if it has any, and those of its position otherwise, never a mix of both. Like a membership or an employment, a responsibility has no address, since nothing refers to it. CERIF-Core has no such class: it is also typed as `Involvement`, which CERIF defines, so that it can be found without knowing ours. Raised with euroCRIS ([CERIF-Core issue 40](https://github.com/EuroCRIS/CERIF-Core/issues/40)).

## 6. Requirements

**Functional**
1. Consume structure, person and document events from the `graph` exchange.
2. For each signalled entity: read, decide, convert, then write or remove.
3. Write a link only if the entity at the other end is published. This is enforced by the core, not by institution rules. A document may still name a contributor who is not published (see decision 14).
4. Log decisions to standard output, as structured lines, and only when a decision changes: an entity entering or leaving publication, with the identifier of the first failing condition. Unchanged decisions are logged at debug level only. A full pass ends with a summary: counts per entity type and per failing condition.
5. Provide a dry-run mode that prints what would be published, and why, to standard output, writing nothing to the store. It also answers on demand why a given entity is or is not published, so that decisions need not be archived.
6. Full pass (`rebuild`), in two steps. First, loop over the source: list every entity through the GraphQL API, type by type (external persons excepted), and sync each one exactly as if an event had been received for it, without emptying the store first. Only the source can reveal entities that have become publishable. Then, loop over the store: list its graphs and clean up the leftovers, i.e. the graphs that the first step did not write. Only the store keeps track of what no longer exists in the source. A leftover entity graph is checked against the source: deleted if its entity no longer exists, synced otherwise. The graph of a shared object is deleted if no entity graph of the store refers to it any more, directly or through another shared object. A graph whose IRI this service could not have built is deleted. A failure to read the source or the store never causes a deletion: leftovers are only handled once the source has been listed completely, and the pass stops before its first write if the source lists no entity of a type while the store holds graphs of that type, or no structure while the store holds any graph. Types are synced in the order of their dependencies, structures first.
7. Print the effective list of rules, with the origin of each (default, replaced, disabled, added) and a human-readable text per rule identifier, in French.
8. Ignore `unchanged` events, harvesting events and change-outcome events.
9. Log every replaced or disabled default rule at startup. Disabling an unknown identifier is an error.

**Non-functional**
1. Deny by default: no rule, missing data or an error all mean "not published".
2. Idempotent: processing the same message twice gives the same result; ordering does not matter.
3. The store's write endpoints are reachable from the internal network only; the public proxy forwards read queries only. This matters all the more as Oxigraph ships without authentication.
4. No outbound network access for the store: Oxigraph enables federated queries by default, which would let a public query reach internal services.
5. The `uid` of an internal person or structure never appears in a public IRI, nor does any Neo4j internal identifier or local identifier.
6. Rules and conversion perform no I/O and are testable from fixture files.

## 7. Architecture

**CRISalid open data** is a Python service that publishes the public subset of a CRISalid institutional knowledge graph as CERIF linked data, in a triple store exposed through a public read-only SPARQL endpoint.

It follows the knowledge graph maintained by crisalid-ikg. For each entity that changes, it re-reads the entity, decides whether it may be published, converts its public view to CERIF triples and overwrites the entity's named graph in the triple store. It never writes to the source graph.

Three jobs, kept apart:

- **Decide**: publication rules, a default set that each institution can override. Whether a piece of data is public is not stored in the graph; it is deduced by rules.
- **Convert**: mapping to CERIF. Whatever has no CERIF equivalent is dropped, because conversion only emits what it knows. The type of a structure is the only exception (see decision 19).
- **Write**: replace or delete named graphs in the store.

### Layers

```
crisalid-ikg                                   scheduler / operator
   │  RabbitMQ events (exchange `graph`)            │  `rebuild`
   ▼                                                │
Messaging layer  (app/messaging/)                   │
  ├─ connection, queue declarations, ack / nack     │
  └─ decodes the envelope → Signal(entity_type, uid, action)
        │                                           │
        ▼                                           ▼
Pipeline  (app/pipeline.py)  —  sync(entity_type, uid), the single code path
  ├─ source   (app/source/)    GraphQL read → Pydantic models
  ├─ rules    (app/rules/)     decision + public view (defaults + overrides)
  ├─ mapping  (app/mapping/)   public view → CERIF triples; IRI minting
  ├─ impact   (app/impact.py)  neighbours to re-sync
  └─ store    (app/store/)     RdfStore interface
        │  SPARQL 1.1 Protocol + Graph Store Protocol
        ▼
Triple store  ──►  reverse proxy (read queries only)  ──►  public
```

`rules` and `mapping` perform **no I/O**: an object goes in, a decision or triples come out. RabbitMQ, GraphQL and the store sit at the edges and are replaceable.

### Queues and messages

The primary driver of work is **AMQP** (RabbitMQ). The service binds a single queue to the `graph` exchange (topic, at-least-once delivery), for both modes. Each binding is added with the entity type it is about: those of structures and people are in place, that of documents is not yet. A new type needs a full pass anyway.

| Queue | Binding | Dead-letter queue |
|---|---|---|
| `crisalid-open-data` | `event.structures.structure.*.*`, `event.people.person.*.*`, `event.documents.document.*.*` | `dlq.crisalid-open-data` |

There is no separate queue for interactive messages: giving them priority would serve a waiting user, and there is none here. A large batch of people or documents does not hold the queue for long, since most of its messages are `unchanged` events, acknowledged without any work. A load of structures gives an `updated` event for each of them, which costs a few short requests.

The dead-letter queue is bound to `dlx.graph` with the source queue name as routing key. A message whose handler raises is rejected without requeue, except while the source or the store is unreachable: the message is then kept and retried, at growing intervals of one minute at most, without limit.

- **The message is only a signal.** Its payload is never converted. State is always re-read from GraphQL, so duplicates and ordering do not matter.
- `unchanged` events, harvesting events and change-outcome events are acknowledged and ignored.
- `deleted` is re-read like the rest, since the entity may still exist. Whatever the action, an entity that is not in the source any more has its graph removed and its neighbours re-synced. For an internal person or structure, the address of the graph comes from the `public_id` of the message, the one case where the payload is used beyond the `uid`; for the other types, the `uid` is enough.

The message catalog is at https://crisalid-esr.github.io/crisalid-deployment/map/message_catalog.html.

### The sync function

`sync(entity_type, uid)` is called by the listener and by the full pass alike:

1. Read the entity from GraphQL (`None` if it no longer exists): by `uid` when the call comes from a message, by the identifier found in the graph IRI when it comes from the store.
2. Apply the rules: publishable or not, with the identifier of the first failing condition.
3. Publishable: build the public view, convert it, **replace the whole named graph**, and replace the graph of each shared object it refers to. Otherwise: delete the entity's graph.
4. If the entity entered or left publication, queue every entity pointing to it for a sync of its own.

No diff is ever computed: an entity's triples are always recomputed in full.

### Named graphs and link ownership

One named graph per entity. A link is written **once**, in the graph of the entity that owns it: the one whose sync reads the link again and whose events signal its changes. Responsibilities, which trigger events of both their ends, are attached to the person by convention. **No inverse triples**: the other direction is obtained by query. After each full pass, control queries check that the actor of every membership, employment and responsibility is the entity of the graph that holds it, and that every responsibility has a code of the closed list.

| Entity graph | Carries |
|---|---|
| Structure | its own properties; its links to parent and supervising structures |
| Person | its own properties; memberships, employments, responsibilities |
| Document | its own properties; its contributions, each with its affiliation statements and, if the contributor is not published, a description of the contributor |
| Later types (projects, equipment, events, awards, editorial activities) | **open**: the owner of their links, such as the ownership of equipment, is chosen when each type is designed |

The first version covers structures, people and documents. The target adds projects, equipment, events, awards, editorial activities: each new entity type gets a row in this table and follows the same rule.

A link is written only if the entity at the other end is published. This is enforced by the core, not left to institution rules.

**Internal and external persons.** The two do not get the same public view. An internal person is described: name, identifiers, memberships, employments, responsibilities. An external person is not an entity of the store: it has no IRI and no graph, is neither listed by the full pass nor synced, and its events are acknowledged and ignored. It appears only as a blank node on its contributions, with its name and public identifiers, and never carries a membership or an employment. An internal person who is not published appears in the same way. If an external person becomes internal and is published, their documents are re-synced like those of any person entering publication. An affiliation statement belongs to the contribution that bears it, so it is written in the document graph; the organisation it cites is a shared object, with a graph of its own.

Neighbours to re-sync come from GraphQL when the entity still exists, and from the store (`graphs_mentioning(iri)`) when it was deleted. In both cases they are also looked for through external structures. Each is synced once per message at most.

**IRIs.** An entity's IRI is `{PUBLIC_BASE_IRI}/{entity_type}/{id}`, and its named graph has the same IRI. Identifiers are percent-encoded, since some of them are URLs (concepts). The identifier is chosen by this table, with no fallback from one row to another:

| Object | Identifier used in its IRI |
|---|---|
| Internal person, internal structure | `public_id`. Never their `uid`, which embeds a local identifier |
| External structure (kind `external-structure`) | `uid` (built on public identifiers) |
| Document, authority organisation | `uid` (already a random UUID) |
| Journal, concept | `uid` (derived from public identifiers) |
| Contribution, membership, employment, responsibility and its position, contributor who is not published (every external person included) | none: blank nodes |

The entity type and the identifier can be read back from a graph IRI, which is how a leftover entity graph is checked against the source: a GraphQL query filtered on `public_id` or on `uid`, depending on the type. An IRI that cannot be read back is that of an unknown graph, which the full pass deletes. Blank nodes are safe here because the graph that holds them is always rewritten as a whole.

**Shared objects** are referred to by several entities and have no event of their own: journals, concepts, external organisations. They cannot be attached to a single entity, so each has a named graph of its own:

- it is rewritten by the sync of any entity that refers to it (same content whoever writes it);
- it is published when a published entity refers to it, through a public view like any other;
- it is never deleted by an entity sync. The full pass removes it once nothing in the store refers to it, when it cleans up leftover graphs.

Never copy the description of a shared object into the graphs that refer to it: stale copies would show two values for the same property.

### Publication rules

Rules are Python code. The service ships a cautious **default rule set** (`app/rules/defaults/`), which applies as is when no institution module is given. An institution module, named by the `RULES_MODULE` setting, overrides it in whole or in part, always by rule identifier:

- **replace** a default condition: register a condition with the same identifier;
- **disable** a default condition: `disable("PERS-02")`. Disabling an unknown identifier is an error;
- **add** a condition: a new identifier, with an institution prefix (`P1-PERS-10`);
- **replace** the public view of an entity type;
- **discard** all defaults: `RULES_USE_DEFAULTS=false`.

Every replaced or disabled default rule is logged at startup. `rules list` prints the **effective** list, with the origin of each rule (default, replaced, disabled, added).

The core guarantees are **not** overridable: deny by default, no link to an unpublished entity, conversion limited to the public view, an affiliation statement never turned into a membership or an employment.

Whatever their origin, rules follow the same shape:

- One function per condition, registered with a stable identifier (`PERS-01`, …) and a description. An entity is published only if **all** conditions for its type pass.
- One function per entity type builds the **public view**. `mapping` only ever receives that view, never the full entity.
- Any reason not to publish must be a condition, so that it shows up whenever the decision is logged or explained. Never hide a rule inside a public view.
- Conditions receive a context giving `is_published(entity_type, uid)` and the current date (injected, so tests are reproducible). No default rule uses the date: it is there for an institution that wants a date-dependent rule, which only takes effect at the next full pass.
- Dependencies go one way only: structures depend on nothing, people on structures, documents on people and structures.
- **Deny by default**: no rule for a type, missing data or an exception all mean "not published".
- Default conditions for structures and people: see decision 15.
- The default rule set also includes this condition: a document flagged `to_be_deleted` is not published. It is a duplicate awaiting removal; the surviving document is the one that is published, and links to the absorbed one are dropped like any link to an unpublished entity.

Decisions are logged to standard output, as structured lines, and only when they change: an entity entering or leaving publication, with the identifier of the first failing condition. Unchanged decisions appear at debug level only, and a full pass ends with a summary. Decisions are not archived: rules being pure functions, the reason for any decision can be recomputed at any time with `sync --dry-run`.

### Store interface

`RdfStore` (`app/store/`) is the only way to reach the triple store. No SPARQL leaves this layer.

- `replace_graph(graph_iri, triples)`, `delete_graph(graph_iri)`, `has_graph(graph_iri)`, `list_graphs()`, `graphs_mentioning(iri)`, and `find_forbidden(base_iri)` for the control queries
- Implementations: HTTP store (SPARQL 1.1 Protocol + Graph Store Protocol), in-memory (tests), dry-run (reads the real store and keeps the writes in memory, so that the pass sees the store as it would be and announces the right deletions).

Oxigraph is the store of the first deployment, **not** a dependency of the design. Nothing outside the HTTP implementation may assume it.

### Command line and full pass

`app/cli.py` is a **Typer** CLI:

```
listen            — consume events and sync continuously
rebuild           — sync every entity, then delete leftover graphs [--dry-run [--triples]]
sync              — sync one entity by type and uid               [--dry-run]
rules list        — print the effective rules: identifier, origin, wording
```

`rebuild` is a safety net and an operations tool: it applies a change of rules to the whole graph, catches lost messages and removes leftover graphs. It runs on a schedule. It is also the only moment when a date-dependent rule added by an institution takes effect, since the passing of time emits no event.

`rebuild` does not empty the store, so the endpoint stays available. It works in two steps:

1. **Loop over the source.** List every entity through the GraphQL API, type by type (external persons excepted), and sync each one as if an event had been received for it. Only the source can reveal entities that have become publishable.
2. **Loop over the store.** List its graphs (`list_graphs()`) and handle the leftovers. Only the store keeps track of what no longer exists in the source.

A **leftover (orphan) graph** is a graph still in the store that the pass did not write: an entity that no longer exists in the source (a lost `deleted` event), a shared object nothing refers to any more, or a graph at an unknown address. An entity graph is never deleted on the sole ground that the pass did not write it, since the listener may have created it while the pass was running. What happens to a leftover depends on its kind, read from its IRI:

- **Entity graph**: checked against the source. If the entity no longer exists, the graph is deleted; otherwise the entity is synced. If its sync already failed during the pass, the graph is kept.
- **Shared object**: references are looked for in the store, not in the source, once entity graphs are settled. The source would also give links that are not published. The graph is kept if an entity graph refers to it, directly or through another shared object that is kept, and deleted otherwise.
- **Unknown graph**, whose IRI this service could not have built with its current settings (another `PUBLIC_BASE_IRI`, for example): deleted, with a warning in the logs. The store must therefore be dedicated to this service.

A failure never causes a deletion. An entity that cannot be read is counted as failed, its graph is kept and the pass goes on. If the source or the store becomes unreachable, the pass stops without removing leftovers. It also stops, without deleting anything, if the source lists no entity while the store holds graphs: an institution that really has nothing left to publish clears its store by hand.

### Deployment and development environment

Three different things, not to be confused.

**The container image is built and published from this repository**, as for the other components: one image, which runs the listener by default and the full pass on request. Pull requests build and try it, pushes to `dev-main` publish development tags, and git tags publish versions.

**Deployment lives in the crisalid-deployment repository**, not here. Its `docker/` directory holds the Docker Compose configuration of the whole CRISalid stack: one subdirectory per component (`docker/<component>/<component>.yaml`, with an `.env.sample`), assembled by `docker/docker-compose.yaml` through `include`, each service behind a Compose profile. Room will be made there for this service, as a separate change in that repository:

- a component directory for the service itself, e.g. `docker/crisalid-open-data/` (the listener with its health check, and the full pass run on a schedule);
- a component directory for the triple store (Oxigraph for the first deployment) and the public reverse proxy;
- the new queue and its dead-letter queue in `docker/crisalid-bus/definitions.sample.json`;
- the documentation site: `map/message_catalog.qmd` (this service as a new consumer of the `graph` exchange), `map/components.qmd`, and the pages under `dev/`.

**Apart from the image, this repository only holds a development environment**: a small `docker/` directory with a Docker Compose file that runs a triple store (Oxigraph) for local development and tests. It is not what gets deployed, and nothing in crisalid-deployment depends on it.

### Health of the listener

`listen` can answer HTTP requests for `/health`, on a port given by the settings, for the orchestrator only. It is healthy while it consumes its queue. An unreachable source or store does not make it unhealthy, since a restart would not help. The answer gives the state and nothing else, and the port is never published. `rebuild` has no endpoint: its exit status is enough.

### Exposure and security

- The store's write endpoints are reachable from the internal network only. The public proxy forwards read queries only.
- Oxigraph has no authentication and enables federated queries by default: it gets no outbound network access, and its port is never published.
- Control queries that look for forbidden data in the store must always return nothing; keep them in the test suite and run them after each full pass.

## 8. Constraints

- Python. All code, identifiers and comments in English.
- The service runs in a container, without root rights, and assumes no writable filesystem: logs go to standard output (to standard error in a dry run, whose report takes standard output), and nothing is written to local files.
- Oxigraph specifically: a single process on its data directory, since reading it from a second process while another one writes is undefined behaviour.
- The CERIF model is still evolving: conversion stays isolated and versioned.
- RabbitMQ: one queue for both modes, with a dead-letter queue bound to `dlx.graph`, as the other consumers of the `graph` exchange do for theirs.
- Rule dependencies go one way only: structures depend on nothing, people on structures, documents on people and structures.
- Dependencies on other repositories:
  - IKG assigns a `public_id` to every internal person and structure, and the GraphQL API exposes it and allows filtering on it: implemented in both. The deployed Apollo image must include it before the service can run.
  - For people: the GraphQL API exposes responsibilities and `has_documents`, and IKG sends `updated` when the memberships, employments or names of a person change: implemented in both.
  - Before documents: the GraphQL API exposes `to_be_deleted`. Without it, a full pass would publish absorbed documents again.

## 9. Success criteria

- A change in IKG is visible on the endpoint within a few minutes.
- After a full pass, the store equals what a rebuild from scratch would produce.
- Control queries looking for forbidden data always return nothing.
- Every condition has test cases.

## 10. Open questions

- The default conditions for documents, and the overrides of the pilot institution, are still to be defined.
- Which concepts to publish: a concept may have no URI, and CERIF-Core has no subject property for documents.
- For later versions: project events are not republished on the `graph` exchange. Until IKG broadcasts them, projects could reach the store through the full pass only.
- Whether document events use `unchanged` correctly, i.e. only when nothing changed. Not verified. Settled for persons (see section 4) and for structures: in practice their events are never `unchanged` (see section 4).
- SHACL shapes: there are none in CERIF-Core nor in CERIF-ScholarlyPublicationsModule. CERIF-InstrumentsModule not checked.
- Whether to publish a description of the structure types at their addresses under `https://crisalid.org/ns/`, and where to maintain it.
- The IKG intent on public identifiers says that external structures get no address. It has to be corrected (see decision 17).

**Proposed, to be confirmed**

- Syncing a document also re-syncs its internal contributors, including those it no longer lists: a first or last document can change whether a person is published, and sends no person event.
- For a contributor who is not published, drop any identifier type that has several values, since source records may conflict.

**Known limitations**

- Published structures whose parent is not published appear without a parent. They are not attached to a more distant ancestor.
- People who leave the institution are not handled for now: this is a subject of its own. IKG does not process `deleted` messages about people from the directory, so they stay in the graph, and may stay published with undated memberships. A correction cannot be told from a departure until IKG stores the history of memberships.
- Once that history is available, a former doctoral student without documents would stay excluded by an ended membership: `PERS-01` is to be reviewed then.
- A first or last document changes whether a person is published without any person event. Until documents are synced, only a full pass sees it.
- A person who becomes external keeps their graph until the next full pass: their events give no `public_id`, so the listener cannot find its address.
- When a structure changes kind but not publication, its members are not decided again before the next full pass or an event of their own.
- The lists of position codes and of responsibility codes are copied from IKG, and have to be completed when IKG adds one.
- No event is sent when the labels of a responsibility position change: old and new titles coexist until the next full pass.
- The labels of a responsibility itself are free text that nobody checks before publication. An institution can leave them out with its own public view.
- The holder of a responsibility may be missing from the store, typically among administrative staff, since `PERS-01` does not take responsibilities into account.
- The accepted forms of an ORCID are the ranges assigned today, as CERIF describes them. An identifier of a new range would be left out, with a warning in the logs.

## 11. First increment

1. Structures only: `rules`, `mapping` and tests on fixture files, no network.
2. Store writes and the `rebuild` command.
3. RabbitMQ listener.
4. People, with their memberships, employments and responsibilities (done), then documents.
5. Public proxy and opening.

Later versions add the other entity types of the target (projects, equipment, events, awards, editorial activities) and the downloadable full export.