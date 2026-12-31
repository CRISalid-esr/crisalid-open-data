# Tasks

## 1. Project setup

- [x] 1.1 Create `pyproject.toml` (Python 3.14+, `rdflib`, `pydantic`, `pydantic-settings`, `loguru`, `pyyaml`; `pytest` and `pylint` for development) with the `current` pytest marker, and verify that installation succeeds in a new virtual environment
- [x] 1.2 Create `.pylintrc`, following crisalid-ikg, and the `app/` and `tests/` packages; verify that `pylint --rcfile=.pylintrc app/` runs without error
- [x] 1.3 Add `app/settings/` with one class per environment selected by `APP_ENV`, and the settings `PUBLIC_BASE_IRI`, `RULES_MODULE` and `RULES_USE_DEFAULTS`; verify with tests for a missing, relative and trailing-slash base
- [x] 1.4 Add a `README.md` covering installation, settings and tests; verify that the documented commands run as written

## 2. Models

- [x] 2.1 Add the source models of a structure (`app/models/source/`): types, `public_id`, `uid`, `external`, labels, identifiers, inclusions and memberships; verify that a synthetic JSON fixture loads
- [x] 2.2 Add `PublicStructure`, `StructureRef` and the enumeration of public identifier types (`app/models/public/`); verify with tests that a `local` identifier, a `uid` and any extra field are refused

## 3. Public IRIs

- [x] 3.1 Implement building and parsing in `app/mapping/iris.py`; verify with tests for both kinds of structure, both lists of types (same IRI whatever the base), percent-encoding, round trip, foreign IRI and internal structure without `public_id`

## 4. Rule engine

- [x] 4.1 Implement the registry, the evaluation context and `Decision`, with denial by default and reserved identifiers; verify with tests for no rule, an error in a condition, and several failing conditions
- [x] 4.2 Implement loading of the defaults and of an institution module (replace, disable, add, replace a view, discard the defaults); verify with test modules for each case and for each invalid override
- [x] 4.3 Log replaced and disabled conditions, and provide the effective list with origins and French wordings; verify that the log and the list match, and that every default condition has a wording
- [x] 4.4 Implement pruning of links to unpublished structures after the view is built; verify with a custom view that keeps a forbidden link
- [x] 4.5 Document how to write an institution module in `docs/rules.md`; verify by loading the documented example in a test

## 5. Default rules for structures

- [x] 5.1 Implement `STRUCT-01` and its French wording; verify with one fixture per known kind, and for a unit of unknown kind
- [x] 5.2 Implement the default public view of a structure; verify with a fixture holding local, unknown and public identifiers

## 6. Conversion to CERIF

- [x] 6.1 Declare the CERIF terms, the CERIF-Core commit and the mapping version in `app/mapping/cerif.py`; verify with a test comparing the terms used with the list recorded for that commit
- [x] 6.2 Convert names, acronyms, descriptions and identifiers; verify against expected Turtle files, including undetermined and invalid languages
- [x] 6.3 Convert structure types to `dcterms:type`, and document the two lists of codes in `docs/structure-types.md`; verify against expected Turtle files with a known, a missing and an unknown national type, and check with a test that no other property outside CERIF and RDF is used
- [x] 6.4 Convert inclusions (no date, start date only, end date) and memberships (dated and undated, with and without a position); verify against expected Turtle files

## 7. Integration checks

- [x] 7.1 Test the whole chain, from source fixture to triples, on a synthetic institution with a research unit, a team, a doctoral school under an administrative unit, a support unit and an external supervising institution; verify that the graphs match the expected Turtle files, that the doctoral school keeps its parent, and that an institution module excluding support units removes the graph of the support unit and the links to it
- [x] 7.2 Test on that same set that no `uid` of an internal structure appears in any triple, and no `local` value as an identifier or within an IRI
- [x] 7.3 Run `APP_ENV=TEST pytest` and `pylint --rcfile=.pylintrc app/`; verify that both succeed
