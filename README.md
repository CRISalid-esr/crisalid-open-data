# CRISalid open data

CRISalid open data publishes the public subset of a CRISalid institutional knowledge graph as linked data, expressed in [CERIF](https://github.com/EuroCRIS/CERIF-Core).

The project is at an early stage: it decides which structures may be published and converts them to CERIF triples. It does not read the graph nor write to a triple store yet. See the [intent document](docs/intents/init.md).

## Installation

Python 3.14 or later is required.

```bash
python3.14 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Settings

Settings are read from environment variables. `APP_ENV` selects the environment: `PROD` (default), `DEV`, which also reads a local `.env` file, or `TEST`, which needs no configuration.

For local development, start from the example file:

```bash
cp .env.example .env
export APP_ENV=DEV
```

| Variable | Required | Meaning |
|---|---|---|
| `PUBLIC_BASE_IRI` | yes | Base of all public addresses, such as `https://data.example.org`: an absolute `http` or `https` IRI, without query or fragment |
| `RULES_MODULE` | no | Python module with the publication rules of the institution |
| `RULES_USE_DEFAULTS` | no | `false` discards the default rules (default: `true`) |

## Documentation

- [Publication rules](docs/rules.md), and how an institution overrides them
- [Structure types](docs/structure-types.md) used in the published data

## Tests

Tests need no running service. Run them from the project root:

```bash
APP_ENV=TEST pytest
pylint --rcfile=.pylintrc app/
```
