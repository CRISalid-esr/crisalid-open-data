"""
Core of the decision: what no institution module can override.
"""
from dataclasses import dataclass
from typing import Optional

from pydantic import ValidationError

from app.models.errors import describe_validation_error
from app.models.public.base import PublicModel
from app.models.source.base import EntityIdentity
from app.rules.context import EvaluationContext
from app.rules.entity_types import EntityType, targets, type_of
from app.rules.registry import RuleSet

NO_RULE = "CORE-NO-RULE"
NO_PUBLIC_ID = "CORE-NO-PUBLIC-ID"
INVALID_VIEW = "CORE-INVALID-VIEW"
EXTERNAL = "CORE-EXTERNAL"


class ContractError(Exception):
    """A condition or a view misbehaves. Its message holds no value from the source."""


@dataclass(frozen=True)
class Decision:
    """
    Whether an entity is published and, if not, why: the identifier of the first failing
    condition, or a reserved one. `error` is set when the refusal comes from an error.
    """
    published: bool
    failed_condition: Optional[str] = None
    error: Optional[str] = None


@dataclass(frozen=True)
class Publication:
    """A decision and, when it is positive, the public view to convert."""
    decision: Decision
    view: Optional[PublicModel] = None


class RuleEngine:
    """Applies the effective rules to entities of any type."""

    def __init__(self, rules: RuleSet):
        self._rules = rules

    def evaluate(self, entity: EntityIdentity, context: EvaluationContext) -> Decision:
        """
        Decide whether an entity is published

        :param entity: the entity
        :param context: current date and publication state of the other entities
        :return: the decision
        """
        return self._decide(entity, context).decision

    def publish(self, entity: EntityIdentity, context: EvaluationContext) -> Publication:
        """
        Decide whether an entity is published and prepare what will be converted

        :param entity: the entity
        :param context: current date and publication state of the other entities
        :return: the decision, with the public view if the entity is published
        """
        publication = self._decide(entity, context)
        if publication.view is None:
            return publication
        return Publication(
            publication.decision, _prune_links(entity, publication.view, context)
        )

    def _decide(self, entity: EntityIdentity, context: EvaluationContext) -> Publication:
        entity_type = type_of(entity)
        if entity_type is None:
            return Publication(Decision(False, EXTERNAL))
        refusal = self._check_core(entity_type, entity)
        if refusal is None and not entity_type.shared:
            refusal = self._check_conditions(entity_type, entity, context)
        if refusal is not None:
            return Publication(refusal)
        try:
            view = self._build_view(entity_type, entity)
        except Exception as error:  # pylint: disable=broad-exception-caught
            return Publication(Decision(False, INVALID_VIEW, _describe(error)))
        return Publication(Decision(True), view)

    def _check_core(
            self, entity_type: EntityType, entity: EntityIdentity
    ) -> Optional[Decision]:
        if entity_type.shared:
            has_rule = self._rules.view(entity_type.name) is not None
        else:
            has_rule = bool(self._rules.conditions(entity_type.name))
        if not has_rule:
            return Decision(False, NO_RULE)
        if entity_type.ref(entity) is None:
            return Decision(False, NO_PUBLIC_ID)
        return None

    def _check_conditions(
            self, entity_type: EntityType, entity: EntityIdentity, context: EvaluationContext
    ) -> Optional[Decision]:
        for rule in self._rules.conditions(entity_type.name):
            try:
                passed = rule.check(entity, context)
                if not isinstance(passed, bool):
                    raise ContractError(f"the condition returned {type(passed).__name__}, not bool")
            except Exception as error:  # pylint: disable=broad-exception-caught
                return Decision(False, rule.identifier, _describe(error))
            if not passed:
                return Decision(False, rule.identifier)
        return None

    def _build_view(self, entity_type: EntityType, entity: EntityIdentity) -> PublicModel:
        build, model = self._rules.view(entity_type.name), entity_type.public_model
        if build is None:
            raise ContractError("no public view is registered")
        view = build(entity)
        if not isinstance(view, model):
            raise ContractError(f"the view returned {type(view).__name__}, not {model.__name__}")
        # model_copy and model_construct skip validation: do it again on plain data
        view = model.model_validate(view.model_dump(warnings=False))
        if view.ref != entity_type.ref(entity):
            raise ContractError("the view designates another entity")
        return view


def _prune_links(
        entity: EntityIdentity, view: PublicModel, context: EvaluationContext
) -> PublicModel:
    """Keep only the links to published entities that the source holds, with their nature."""
    kept = {}
    for name in type_of(entity).links:
        allowed = {
            type_of(target).ref(target) for target in targets(entity, name)
            if _is_published(target, context)
        }
        kept[name] = tuple(link for link in getattr(view, name) if link.target in allowed)
    return view.model_copy(update=kept)


def _is_published(target: EntityIdentity, context: EvaluationContext) -> bool:
    # No condition applies to a shared object, but its view may be missing or invalid
    target_type = type_of(target)
    return (
        target_type is not None
        and context.is_published(target_type.name, target.uid) is True
    )


def _describe(error: Exception) -> str:
    """Describe an error without the values it holds, which may not be public."""
    if isinstance(error, ContractError):
        return str(error)
    if isinstance(error, ValidationError):
        return describe_validation_error(error)
    return type(error).__name__
