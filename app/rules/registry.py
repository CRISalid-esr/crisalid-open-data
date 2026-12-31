"""
Registration of the conditions and public views, by the defaults then by an institution.
"""
import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple

from app.rules.context import EvaluationContext

STRUCTURE = "structure"
EXTERNAL_STRUCTURE = "external-structure"

# Shared objects have a public view but no condition: they are published because a
# published entity refers to them.
CONDITION_TYPES = frozenset({STRUCTURE})
VIEW_TYPES = frozenset({STRUCTURE, EXTERNAL_STRUCTURE})

RESERVED_PREFIX = "CORE-"
_DEFAULT_IDENTIFIER = re.compile(r"[A-Z]+-\d{2}")
_INSTITUTION_IDENTIFIER = re.compile(r"[A-Z0-9]+-[A-Z]+-\d{2}")

Check = Callable[[Any, EvaluationContext], bool]
View = Callable[[Any], Any]


class RulesError(Exception):
    """Raised when the rules cannot be loaded as intended. The service must not start."""


class Origin(str, Enum):
    """Where an effective rule comes from."""
    DEFAULT = "default"
    REPLACED = "replaced"
    DISABLED = "disabled"
    ADDED = "added"


@dataclass(frozen=True)
class Rule:
    """A condition of the effective list."""
    entity_type: str
    identifier: str
    check: Check
    origin: Origin
    wording: Optional[str] = None  # in French; None when an institution gives none


class RuleSet:
    """The effective rules, once loaded."""

    def __init__(self, rules: Tuple[Rule, ...], views: Dict[str, View]):
        self._rules = rules
        self._views = dict(views)

    @property
    def rules(self) -> Tuple[Rule, ...]:
        """The effective list, disabled conditions included, in order of evaluation."""
        return self._rules

    def conditions(self, entity_type: str) -> Tuple[Rule, ...]:
        """The conditions to evaluate for an entity type, in order."""
        return tuple(
            rule for rule in self._rules
            if rule.entity_type == entity_type and rule.origin is not Origin.DISABLED
        )

    def view(self, entity_type: str) -> Optional[View]:
        """The function that builds the public view of an entity type, if any."""
        return self._views.get(entity_type)


class RuleRegistry:
    """
    Collects conditions and views. An institution module receives it in its `register`
    function, once the defaults are in place.
    """

    def __init__(self) -> None:
        self._rules: List[Rule] = []
        self._views: Dict[str, View] = {}
        self._defaults_closed = False
        self._overridden_views: set = set()

    def close_defaults(self) -> None:
        """End the registration of defaults: whatever follows is an override."""
        self._defaults_closed = True

    def condition(
            self, entity_type: str, identifier: str, wording: Optional[str] = None
    ) -> Callable[[Check], Check]:
        """
        Decorator registering a condition: a function that receives the entity and the
        evaluation context, and returns True if the entity may be published

        :param entity_type: type of the entities the condition applies to
        :param identifier: that of a default condition to replace it, or a new one with
            an institution prefix (P1-STRUCT-10) to add a condition
        :param wording: what the condition requires, in French
        """
        def decorator(check: Check) -> Check:
            self._register(entity_type, identifier, wording, check)
            return check

        return decorator

    def view(self, entity_type: str) -> Callable[[View], View]:
        """
        Decorator registering the function that builds the public view of an entity type,
        in place of the current one

        :param entity_type: type of the entities the view applies to
        """
        def decorator(view: View) -> View:
            if entity_type not in VIEW_TYPES:
                raise RulesError(f"Public view of an unknown entity type: {entity_type}")
            if self._defaults_closed:
                if entity_type in self._overridden_views:
                    raise RulesError(f"Public view registered twice: {entity_type}")
                self._overridden_views.add(entity_type)
            self._views[entity_type] = view
            return view

        return decorator

    def disable(self, identifier: str) -> None:
        """
        Disable a default condition

        :param identifier: identifier of the condition
        """
        index = self._index(identifier)
        if index is None:
            raise RulesError(f"Cannot disable {identifier}: no default condition has it")
        rule = self._rules[index]
        if rule.origin is not Origin.DEFAULT:
            raise RulesError(f"Cannot disable {identifier}: it is already {rule.origin.value}")
        self._rules[index] = Rule(
            rule.entity_type, identifier, rule.check, Origin.DISABLED, rule.wording
        )

    @property
    def overridden_views(self) -> Tuple[str, ...]:
        """Entity types whose public view was given by the institution module."""
        return tuple(sorted(self._overridden_views))

    def build(self) -> RuleSet:
        """Freeze the effective rules."""
        return RuleSet(tuple(self._rules), self._views)

    def _index(self, identifier: str) -> Optional[int]:
        return next(
            (i for i, rule in enumerate(self._rules) if rule.identifier == identifier), None
        )

    def _register(
            self, entity_type: str, identifier: str, wording: Optional[str], check: Check
    ) -> None:
        if entity_type not in CONDITION_TYPES:
            raise RulesError(f"Condition {identifier} is for an unknown entity type: {entity_type}")
        if identifier.startswith(RESERVED_PREFIX):
            raise RulesError(f"Condition {identifier} uses the reserved prefix {RESERVED_PREFIX}")
        index = self._index(identifier)
        if index is None:
            self._rules.append(self._new_rule(entity_type, identifier, wording, check))
            return
        current = self._rules[index]
        if not self._defaults_closed or current.origin is not Origin.DEFAULT:
            raise RulesError(
                f"Condition {identifier} is registered, but it is already {current.origin.value}"
            )
        if current.entity_type != entity_type:
            raise RulesError(f"Condition {identifier} applies to {current.entity_type}")
        self._rules[index] = Rule(entity_type, identifier, check, Origin.REPLACED, wording)

    def _new_rule(
            self, entity_type: str, identifier: str, wording: Optional[str], check: Check
    ) -> Rule:
        if self._defaults_closed:
            pattern, origin = _INSTITUTION_IDENTIFIER, Origin.ADDED
            expected = "an institution prefix, as in P1-STRUCT-10"
        else:
            pattern, origin = _DEFAULT_IDENTIFIER, Origin.DEFAULT
            expected = "the form STRUCT-01"
        if not pattern.fullmatch(identifier):
            raise RulesError(f"New condition {identifier}: its identifier must have {expected}")
        return Rule(entity_type, identifier, check, origin, wording)
