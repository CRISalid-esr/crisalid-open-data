# Tasks

## 1. Setup

- [x] 1.1 Add `httpx`, `typer` and `pytest-asyncio` to `pyproject.toml`; verify that installation succeeds in the virtual environment and that the existing tests pass
- [x] 1.2 Add the settings `GRAPHQL_URL`, `GRAPHQL_API_KEY` (optional, never shown), `STORE_QUERY_URL` and `STORE_GRAPH_URL`, with test values, and document them in `.env.example` and the README; verify with tests for a missing address and for a key that does not appear when the settings are printed

## 2. Rules engine

- [x] 2.1 Make links to external structures depend on `context.is_published`, and update the test that states the former behaviour and `docs/rules.md`; verify with a test where the view of an external structure fails and the link is left out

## 3. Triple store

- [x] 3.1 Define `RdfStore` with its shared SPARQL queries, and the in-memory implementation; verify with tests for replacement without residue, deletion of a missing graph, listing, and mentions that exclude the graph's own IRI
- [x] 3.2 Implement the HTTP store; verify with a simulated transport the method, address, encoding of the graph IRI, content type and body, and that an error status or a timeout raises an error
- [x] 3.3 Add `docker/docker-compose.yaml` with Oxigraph at a fixed version on `127.0.0.1`, and document it in the README; verify by running the tests of 3.1 against it by hand, with synthetic data: `PUT` replaces the whole graph, a deleted graph is no longer listed, percent-encoded graph IRIs come back unchanged
- [x] 3.4 Implement the dry-run store over another store; verify with tests that reads reflect the simulated writes and deletions, and that the wrapped store receives no write
- [x] 3.5 Implement `find_forbidden`; verify with one test per scenario of the specification, each with a graph that breaks the rule, one test on the graphs of the synthetic institution that finds nothing, and that no result repeats a forbidden value

## 4. Source

- [x] 4.1 Implement the GraphQL client: key header, timeout, errors told apart (unreachable or refused, error in the answer), no stack trace in messages; verify with a simulated transport, including an answer with both data and errors
- [x] 4.2 Implement the reading of structures: paged list of `uid`s, full read by `uid`s, search by `public_id`, conversion of `edges` to links; verify with synthetic answers, including several pages, an unknown `uid`, a missing `external` and invalid data that is not repeated in the error
- [x] 4.3 Add a fake source for tests, built from `tests/fixtures/institution.json`; verify that it gives the same structures as the fixture

## 5. Sync

- [x] 5.1 Implement the loading of an entity and its link targets, level by level, and the evaluation context built on it; verify with tests for a chain of parents, a loop of links, a target that no longer exists, a question about an entity that was not loaded, and conditions that depend on each other in a loop
- [x] 5.2 Implement `sync(uid)`: replace or delete, shared graphs first, outcome returned; verify with tests for each scenario of `entity-sync`, comparing the store with the files of `tests/expected/institution/`
- [x] 5.3 Log changes of decision as JSON lines on standard output; verify with tests for an entity entering, leaving and unchanged

## 6. Full pass

- [x] 6.1 Implement the first step, the counting of failures and the stop when a service is unreachable; verify with tests for one failing entity, a source lost during the pass and an empty source
- [x] 6.2 Implement the removal of leftovers; verify with tests for a lost deletion, a replaced `public_id`, a structure created during the pass, a failed entity whose graph is kept, an unreferenced external structure, two that refer to each other, and a graph written with another base, which is deleted with a warning
- [x] 6.3 Run the checks for forbidden data after the pass and print the summary; verify with tests for the counts per condition and for a violation placed in the store
- [x] 6.4 Add the `rebuild` command with `--dry-run` and `--triples`, and its exit status, and document it in the README, stating that the store must be dedicated to the service and that a dry run should come first; verify with command tests for success, failure and dry run, and by checking that `--triples` output parses as TriG

## 7. Integration checks

- [x] 7.1 Test that a full pass on a store holding outdated, orphan and missing graphs gives the same content as a pass on an empty store, and that a dry run announces exactly what the real pass then does
- [x] 7.2 On the local stack, run `rebuild --dry-run`, then `rebuild` twice on the development store; verify that the dry run announces what the first pass does, that the second changes no decision and deletes nothing, and that the checks find nothing. Keep the output out of versioned files
- [x] 7.3 Amend `docs/intents/init.md`: references to shared objects are looked for in the store, unknown graphs are deleted, an empty source stops the pass; verify that sections 6 and 7 agree with the specifications
- [x] 7.4 Run `APP_ENV=TEST pytest` and `pylint --rcfile=.pylintrc app/`; verify that both succeed
