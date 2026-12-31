# AGENTS.md
@AGENTS.local.md

## Git branches

- All development starts from a clean `dev-main`: no uncommitted change.
- The work itself is done on a feature branch created from `dev-main`, never directly on `dev-main` or `main`.
- Before changing anything, check the current branch. Go on only in two cases:
  - you are on a clean `dev-main`: create the feature branch, then work on it;
  - you are on a feature branch whose name matches the work at hand.
- In any other case, **stop** and ask the user: another branch, a feature branch about something else, a `dev-main` that is not clean.
- Commit only when the user tells you to.
- Never push. The user pushes and opens the pull request.

## Git commits

- Commit messages must be short and to the point. A short bullet lists, no detailed explanations.
- Do not add a `Co-Authored-By` trailer or any other signature to commits.
- Do not add Claude.md
- Always run pylint before committing:
  ```bash
  pylint --rcfile=.pylintrc app/
  ```
  The score must not regress. Fix all E-level (error) issues; fix or suppress C/W/R issues with inline `# pylint: disable=<code>` comments when the warning is a false positive or acceptable trade-off.

## Language

All code, identifiers, comments, docstrings, log messages and commit messages are in English. The only French text in the repository is the human-readable wording of publication rules, kept in a separate file keyed by rule identifier.

## Testing

Tests need no running service: rules and mapping are tested from fixture files, the pipeline with the in-memory store and a fake source.

```bash
# Run all tests
APP_ENV=TEST pytest

# Run specific tests
# Add `import pytest` and `@pytest.mark.current` to the target test functions, then:
APP_ENV=TEST pytest -m current
# Always run from the project root.
# Always remove @pytest.mark.current before committing.
```

- Fixtures are **synthetic**. Never build a fixture from a real GraphQL response or a real message.
- Every condition has test cases: one fixture per expected outcome.
- Mapping tests compare the produced triples with an expected Turtle file.

## Key conventions

- All I/O (AMQP, GraphQL, store) is **async/await**.
- Pydantic models are defined in `app/models/`; they are the only way data travels between layers. Public views are distinct model classes.
- Settings are environment-specific subclasses in `app/settings/`; selected via `APP_ENV`.
- Public IRIs are built in one place (`app/mapping/`), from the `PUBLIC_BASE_IRI` setting and an identifier fixed per kind of object: `public_id` for internal persons and structures, `uid` for the rest (table in `docs/intents/init.md`, section 7, "IRIs"). Never fall back from one to the other: the `uid` of an internal person or structure embeds a local identifier and must never appear in an IRI.
- **CERIF** means here the version currently being developed by euroCRIS, spread over several repositories, including https://github.com/EuroCRIS/CERIF-Core, https://github.com/EuroCRIS/CERIF-ScholarlyPublicationsModule and https://github.com/EuroCRIS/CERIF-InstrumentsModule. It does **not** mean the older CERIF of https://github.com/EuroCRIS/CERIF-DataModel: never take terms or structures from that one. The model is still evolving: keep CERIF terms in `app/mapping/` only, and version the mapping.
