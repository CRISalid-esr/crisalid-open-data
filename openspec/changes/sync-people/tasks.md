# Tasks

Expected Turtle files of structures must not change. Fixtures are synthetic. Nothing read from the real graph, figures included, goes into a versioned file.

## 1. Source of people

- [x] 1.1 Rename `StructuresSource` to `EntitySource`, give `find_referrers` the type of the target, and move paging, the check of answers and the errors without values to a base class; verify that the existing tests of the source pass with only names and calls changed, and that an unknown target type gives no referrer
- [x] 1.2 Add `GraphQLPeople` with `list_uids` and `find_uid`; verify with synthetic answers: several pages, external people left out by the query and again by the client, a missing `external`, no match, two people with the same `public_id`
- [x] 1.3 Add its `read`; verify with synthetic answers: names, identifiers, dates and position code of both kinds of link, labels of the targets, an unknown `uid`, and invalid data of each kind, whose error gives the `uid` and no value
- [x] 1.4 Add its `find_referrers`; verify with synthetic answers: several pages, and no request when the target is not a structure
- [x] 1.5 Add a fake source of people to `tests/fakes.py`, on the synthetic people; verify that its answers agree with the fixture, as is done for structures

## 2. Sync

- [x] 2.1 Choose the conversion by the type of the public view (design decision 4); verify that every public model of `ENTITY_TYPES` has one, and that the existing tests of the pipeline pass
- [x] 2.2 Sync people through `Pipeline`; verify with a test for each scenario of the two added requirements of the `entity-sync` delta, and for the deletion of a person
- [x] 2.3 Make `neighbours_in_source` ask every source; verify with tests for a member, an employee, a person linked both ways to the same structure, a person reached through an external structure, and a person with the same `uid` as a structure
- [x] 2.4 State in `docs/rules.md` when a change of a structure reaches its people; verify that it agrees with the `entity-sync` delta

## 3. Full pass

- [x] 3.1 Handle types in the order of their rank, and stop if a type is empty in the source but not in the store (design decision 5); verify with a test for each scenario of the `full-pass` delta
- [x] 3.2 Plug the source of people into `app/cli.py`; verify with the command tests that a dry run prints decisions about people and the summary counts both types
- [x] 3.3 Update the README: what is published, the dry run to make before the first pass with people, how to hold people back, and the guard per type; verify with a test that a module that disables `PERS-01` publishes nobody and still publishes structures

## 4. Listener

- [x] 4.1 Decode person events; verify with synthetic messages: each action and mode, an external person with a null `public_id`, an unknown routing key, and an error that repeats neither name nor identifier
- [x] 4.2 Bind person events to the queue; verify with the fake channel that both bindings are declared with the same arguments of the queue
- [x] 4.3 Verify the handler with a test for each scenario about people in the `entity-sync` and `event-listener` deltas: a unit that enters and leaves publication, an employer that leaves it, an interruption before the members are synced, an unchanged event, and one member who fails without preventing the others
- [x] 4.4 Update the README: person events, and removal of the binding when going back to an earlier version; verify that it agrees with the migration plan of `design.md`

## 5. Integration checks

- [x] 5.1 Test a full pass, then a dry run, on the synthetic institution with its people, in memory; verify that the graphs equal the existing expected Turtle files, that the control queries find nothing, and that a second pass changes nothing
- [x] 5.2 On a throwaway RabbitMQ container, with fake sources and an in-memory store, start on a queue bound to structure events only, with a message waiting; verify that the message is kept and that person events arrive. Remove the container afterwards
- [x] 5.3 On the local stack, run `rebuild --dry-run`, then `rebuild` on the development store; verify that no person fails for invalid data, that the control queries find nothing, that the graphs of structures are the same as before, and that no query comes close to the timeout. Keep the output out of versioned files and delete it afterwards
- [x] 5.4 Query the development store for the members of a research unit and compare with the GraphQL API; verify that the members published are those that `PERS-01` accepts
- [x] 5.5 Amend `docs/intents/init.md`: bindings in place (section 7), people synced (section 11), guard per type in the full pass (section 6), and the limitation on people who become external (section 10); verify that it agrees with the specifications
- [x] 5.6 Run `APP_ENV=TEST pytest` and `pylint --rcfile=.pylintrc app/`; verify that both succeed
