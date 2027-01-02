# Tasks

Existing expected Turtle files must not change, except those of synthetic people who are given a responsibility. Fixtures are synthetic. Nothing read from the real graph, figures included, goes into a versioned file.

## 1. Models and rules

- [x] 1.1 Add the source models of a responsibility and of its position, and `responsibilities` on `PersonSource` (design decision 2); verify with model tests that dates and labels are optional, and that existing fixtures still load
- [x] 1.2 Add `ResponsibilityCode`, `PublicResponsibility`, and `responsibilities` on `PublicPerson`; verify with model tests that the 14 codes are accepted, and that `TECH_ADMIN`, `FUNC_ADMIN`, an unknown code, a missing code and an extra field are refused
- [x] 1.3 Declare the link in `ENTITY_TYPES`; verify with rules modules that a membership or an employment presented as a responsibility is removed, as is the reverse, and a responsibility in an unpublished structure
- [x] 1.4 Add responsibilities to the default view (design decision 3); verify with a fixture per scenario on codes and titles of the `person-publication` delta, and with a module that tries to publish `TECH_ADMIN`
- [x] 1.5 Verify with a test that a holder of `P50` without documents or research unit is refused by `PERS-01`
- [x] 1.6 Update `docs/rules.md`: content of the public view, separate pruning of responsibilities, and two examples, a view without free-text labels and a condition that accepts holders of chosen codes; verify with tests that both examples work as written

## 2. Conversion

- [x] 2.1 Add the terms `Involvement`, `Position#title` and `Responsibility` to `app/mapping/cerif.py`, the last one as provisional; verify with the two tests of design decision 7
- [x] 2.2 Convert responsibilities; verify against expected Turtle files: bare, dated, start date only, titles in two languages, no title, and two periods of the same position, and that identical responsibilities are written once
- [x] 2.3 Verify that the expected files of structures, memberships and employments are unchanged, and that a local position code appears in no triple

## 3. Search for forbidden data

- [x] 3.1 Extend the ownership check to `Responsibility`; verify with a graph that holds the responsibility of someone else, one without an actor, and a correct one
- [x] 3.2 Add the check on codes; verify with `TECH_ADMIN`, an unknown code, no code and an accepted code, and that the codes of memberships and employments are not reported

## 4. Source and sync

- [x] 4.1 Read responsibilities in `GraphQLPeople`; verify with synthetic answers: dates, labels of both kinds, several responsibilities, none, and a missing or repeated organisation or position, whose error gives the `uid` of the person and no value
- [x] 4.2 Look for holders of responsibilities in `find_referrers`; verify with synthetic answers, and make the fake source of people agree
- [x] 4.3 Verify the sync with a test for each new scenario of the `entity-sync` delta, with a person who is neither a member nor an employee of the structure
- [x] 4.4 Update the README: responsibilities among what is published, free-text labels to read in a dry run, and holders synced with their structure; verify that it agrees with the migration plan of `design.md`

## 5. Integration checks

- [x] 5.1 Give responsibilities to people of the synthetic institution, access-control ones included, and run a full pass twice in memory; verify the expected Turtle files, that the control queries find nothing, and that the second pass changes nothing
- [x] 5.2 On the local stack, run `rebuild --dry-run`, then `rebuild` on the development store; verify that no person fails for invalid data, that the control queries find nothing, that no access-control code is in the store, and that the graphs of structures are the same as before. Keep the output out of versioned files and delete it afterwards
- [x] 5.3 Amend `docs/intents/init.md`: decisions 4, 22 and 24, section 7 (control query, shared objects, address table), section 10 (copied list of codes) and section 11; verify that no mention of shared positions or of an address for responsibilities is left
- [x] 5.4 Run `APP_ENV=TEST pytest` and `pylint --rcfile=.pylintrc app/`; verify that both succeed
