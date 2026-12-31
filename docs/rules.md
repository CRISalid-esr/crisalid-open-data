# Publication rules

A structure is published only if every condition of the effective list passes. The service ships default conditions, and an institution can override them with a Python module of its own.

## Settings

| Variable | Effect |
|---|---|
| `RULES_MODULE` | Importable name of the institution module, such as `my_institution.rules`. Its directory must be on `PYTHONPATH`. When it is not set, the default rules apply as they are. |
| `RULES_USE_DEFAULTS` | `false` discards all the defaults, conditions and public views alike. The module must then provide everything: nothing is published for a type that has no condition or no view. |

## Default conditions

| Identifier | Requirement |
|---|---|
| `STRUCT-01` | The internal structure is of a known kind (see [structure types](structure-types.md)) |

External structures go through no condition: they are published because a published structure refers to them. If the public view of an external structure cannot be built, it is not published, and the links to it are left out.

## Writing a module

The module defines a `register` function, which receives the registry once the defaults are in place.

```python
from app.rules.defaults.structures import structure_kind, structure_view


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
```

To disable a default condition, call `registry.disable("STRUCT-01")`. If no other condition is left for the type, nothing of that type is published any more: to publish every structure, replace the condition with one that returns `True`.

### Conditions

- A condition receives the structure as read from the graph (`app/models/source/structure.py`) and a context. It must return `True` or `False`: anything else counts as an error, and the structure is not published.
- `context.today` is the current date, and `context.is_published("structure", uid)` tells whether another internal structure is published (`"external-structure"` for an external one). It only knows the structures that can be reached by following links from the one being decided on; asking about any other is an error, as are conditions that depend on each other in a loop.
- When a structure enters or leaves publication, the structures that point to it are decided again at once, and so on if they change in turn. A condition that asks `context.is_published` about a direct parent is therefore always up to date. One that depends on anything else about another structure, such as its type, its labels or the publication of a more distant ancestor, only takes effect on a change of the structure itself, or at the next full pass.
- Conditions perform no input or output, and never read the clock themselves.
- An added identifier looks like `P1-STRUCT-10`. The prefix `CORE-` is reserved.
- The wording is in French. It is optional, but a condition without one appears as such in the list of rules.

### Public views

- The view of internal structures is registered for `structure`, that of external ones for `external-structure`.
- A view returns a `PublicStructure` (`app/models/public/structure.py`), which has no room for local identifiers. If the view is invalid, the structure is not published.
- A reason not to publish a structure must be a condition, never something hidden in a view: only conditions are listed and named in decisions.

## Errors at startup

The service refuses to start, rather than run with other rules than those intended, when the module cannot be imported or has no `register` function, when it disables an unknown identifier, when it adds one without a prefix, or when it registers the same one twice.

Every replaced or disabled default condition is logged when the rules are loaded.

## What cannot be overridden

- Without a condition, or when a condition fails with an error, nothing is published.
- An internal structure without a `public_id` is not published.
- Links to structures that are not published, internal or external, are removed after the view is built, as are links that the source does not hold.
- Only a valid public view is converted.

When one of these guarantees is the reason of a refusal, the decision gives a reserved identifier:

| Identifier | Reason |
|---|---|
| `CORE-NO-RULE` | No condition for this type of entity |
| `CORE-NO-PUBLIC-ID` | No valid identifier to build a public address |
| `CORE-INVALID-VIEW` | The public view could not be built |
