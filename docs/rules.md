# Publication rules

An entity, structure or person, is published only if every condition of the effective list for its type passes. The service ships default conditions, and an institution can override them with a Python module of its own.

## Settings

| Variable | Effect |
|---|---|
| `RULES_MODULE` | Importable name of the institution module, such as `my_institution.rules`. Its directory must be on `PYTHONPATH`. When it is not set, the default rules apply as they are. |
| `RULES_USE_DEFAULTS` | `false` discards all the defaults, conditions and public views alike. The module must then provide everything: nothing is published for a type that has no condition or no view. |

## Default conditions

| Identifier | Requirement |
|---|---|
| `STRUCT-01` | The internal structure is of a known kind (see [structure types](structure-types.md)) |
| `PERS-01` | The internal person has at least one document, or belongs to a published research unit and to no doctoral school |

`PERS-01` ignores the dates of memberships. A single `DoctoralSchool` label is enough for a structure to count as a doctoral school, whether it is published or not. Documents that are duplicates awaiting removal do not count.

External people are never published as entities, whatever the rules.

External structures go through no condition: they are published because a published structure or person refers to them. If the public view of an external structure cannot be built, it is not published, and the links to it are left out.

## Writing a module

The module defines a `register` function, which receives the registry once the defaults are in place.

```python
from app.rules.defaults.people import CONTRACT_CODES, person_view
from app.rules.defaults.structures import structure_kind, structure_view
from app.rules.refs import structure_ref


def register(registry):
    # Replace a default condition: same identifier
    @registry.condition(
        "structure", "STRUCT-01",
        wording="La structure est d'un type connu, hors unités d'appui.",
    )
    def is_not_a_support_unit(structure, context):
        kind = structure_kind(structure)
        return kind is not None and kind.value != "support_unit"

    # Add a condition: new identifier, with an institution prefix
    @registry.condition(
        "structure", "P1-STRUCT-10",
        wording="La structure a un libellé long.",
    )
    def has_a_long_label(structure, context):
        return len(structure.long_labels) > 0

    # Replace the public view of a type
    @registry.view("structure")
    def view_without_descriptions(structure):
        return structure_view(structure).model_copy(update={"descriptions": ()})

    # Add a condition for people
    @registry.condition(
        "person", "P1-PERS-10",
        wording="La personne est employée par une structure publiée.",
    )
    def has_a_published_employer(person, context):
        return any(
            context.is_published(
                "external-structure" if link.target.external else "structure", link.target.uid
            )
            for link in person.employments
        )

    # Publish the position codes that the default view leaves out
    @registry.view("person")
    def view_with_contracts(person):
        view = person_view(person)
        contracts = {code.value: code for code in CONTRACT_CODES}
        # The default view has no link to a structure without a public address
        sources = [link for link in person.employments if structure_ref(link.target)]
        return view.model_copy(update={"employments": tuple(
            link.model_copy(update={
                "position": link.position or contracts.get(source.position_code)
            })
            for link, source in zip(view.employments, sources, strict=True)
        )})
```

The labels of a responsibility itself are free text that nobody checks before publication. To publish the labels of its position only:

```python
from app.rules.defaults.people import person_view


def register(registry):
    @registry.view("person")
    def view_without_free_text(person):
        return person_view(person.model_copy(update={"responsibilities": tuple(
            link.model_copy(update={"labels": ()}) for link in person.responsibilities
        )}))
```

By default, holding a responsibility does not make a person public. To also publish the people who hold chosen ones, here the president (`P00`) and the secretary general (`P50`):

```python
from app.rules.defaults.people import has_documents_or_research_unit

PUBLIC_FUNCTIONS = {"P00", "P50"}


def register(registry):
    @registry.condition(
        "person", "PERS-01",
        wording="La personne a un document, appartient à une unité de recherche publiée et à "
                "aucune école doctorale, ou exerce une fonction publique dans une structure publiée.",
    )
    def has_documents_research_unit_or_function(person, context):
        return has_documents_or_research_unit(person, context) or any(
            link.position.generic_code in PUBLIC_FUNCTIONS
            and context.is_published("structure", link.target.uid)
            for link in person.responsibilities
        )
```

Dates are ignored here: a person who no longer holds the function is published too.

To disable a default condition, call `registry.disable("STRUCT-01")`. If no other condition is left for the type, nothing of that type is published any more: to publish every structure, replace the condition with one that returns `True`.

### Conditions

- A condition receives the entity as read from the graph (`app/models/source/structure.py`, `app/models/source/person.py`) and a context. It must return `True` or `False`: anything else counts as an error, and the entity is not published.
- A person comes with `has_documents`, and with their memberships, employments and responsibilities. The target of each link gives its `uid`, its `public_id`, whether it is external, and its labels (`types`), which `structure_kind` understands. A responsibility also gives its own `labels` and its `position`, with a `generic_code` and `labels`.
- `context.today` is the current date, and `context.is_published("structure", uid)` tells whether another internal structure is published (`"external-structure"` for an external one). It only knows the entities that can be reached by following links from the one being decided on; asking about any other is an error, as are conditions that depend on each other in a loop.
- Types come in this order: structures, people. A condition may ask about its own type or an earlier one: a condition for people may depend on structures, but one for structures that asks about a person is in error, and the structure is not published.
- When a structure enters or leaves publication, the structures that point to it, its members, its employees and those who hold a responsibility in it are decided again at once, directly or through external structures, and so on if a structure changes in turn. A condition that asks `context.is_published` about a direct parent, a structure of membership, an employer or the structure of a responsibility is therefore always up to date. One that depends on anything else about another structure, such as its type, its labels or the publication of a more distant ancestor, only takes effect on a change of the entity itself, or at the next full pass. For example, when a structure changes kind but stays published, `PERS-01` is not applied again to its members at once.
- Conditions perform no input or output, and never read the clock themselves.
- An added identifier looks like `P1-STRUCT-10`. The prefix `CORE-` is reserved.
- The wording is in French. It is optional, but a condition without one appears as such in the list of rules.

### Public views

- The view of internal structures is registered for `structure`, that of external ones for `external-structure`, and that of people for `person`.
- The view of a structure returns a `PublicStructure` (`app/models/public/structure.py`), that of a person a `PublicPerson` (`app/models/public/person.py`). Neither has room for a `uid` or a local identifier. If the view is invalid, the entity is not published.
- A reason not to publish an entity must be a condition, never something hidden in a view: only conditions are listed and named in decisions.

The public view of a person holds:

- **a name**, which is required: the display name and, if the source gives exactly one structured name, the first and family names. With several structured names, nothing tells which one is current, so none is published;
- **identifiers**, of these types only: `orcid`, `idref`, `idhals`, `idhali`, `scopus`. `eppn`, `local` and `oscar` are refused, even from a module;
- **memberships, employments and responsibilities**, with their dates when they are known. A module cannot present one of these three kinds of link as another;
- **the code of the position** of an employment, from the closed list `PositionCode`. An unknown code is left out. So are, by default, `CDD`, `CDDA`, `CDDB`, `CDDC` and `Stag`, which describe a type of contract or an internship: the first example above shows how to publish them;
- **the code of a responsibility**, which is the generic code of its position, from the closed list `ResponsibilityCode`. A responsibility with any other code, such as `TECH_ADMIN`, is left out as a whole by default. A module cannot publish one: the view would be invalid, and the person not published. The local code of a position is not read at all;
- **the titles of a responsibility**: by default its own labels or, if it has none, those of its position. The two are never mixed, even across languages.

## Errors at startup

The service refuses to start, rather than run with other rules than those intended, when the module cannot be imported or has no `register` function, when it disables an unknown identifier, when it adds one without a prefix, or when it registers the same one twice.

Every replaced or disabled default condition is logged when the rules are loaded.

## What cannot be overridden

- Without a condition, or when a condition fails with an error, nothing is published.
- An internal structure or person without a `public_id` is not published.
- An external person is not published, and no rule is read for them.
- Links to structures that are not published, internal or external, are removed after the view is built, as are links that the source does not hold. For people, this applies to memberships, employments and responsibilities separately.
- Only a valid public view is converted.

When one of these guarantees is the reason of a refusal, the decision gives a reserved identifier:

| Identifier | Reason |
|---|---|
| `CORE-NO-RULE` | No condition for this type of entity |
| `CORE-EXTERNAL` | External person |
| `CORE-NO-PUBLIC-ID` | No valid identifier to build a public address |
| `CORE-INVALID-VIEW` | The public view could not be built |
