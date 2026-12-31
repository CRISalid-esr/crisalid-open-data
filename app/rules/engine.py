"""
Core of the decision: what no institution module can override.
"""
from dataclasses import dataclass
from typing import Optional

from pydantic import ValidationError

from app.models.public.structure import PublicStructure
from app.models.source.structure import StructureIdentity, StructureSource
from app.rules.context import EvaluationContext
from app.rules.refs import structure_ref
from app.rules.registry import EXTERNAL_STRUCTURE, STRUCTURE, RuleSet

NO_RULE = "CORE-NO-RULE"
NO_PUBLIC_ID = "CORE-NO-PUBLIC-ID"
INVALID_VIEW = "CORE-INVALID-VIEW"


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
    view: Optional[PublicStructure] = None


class RuleEngine:
    """Applies the effective rules to structures."""

    def __init__(self, rules: RuleSet):
        self._rules = rules

    def evaluate(self, structure: StructureSource, context: EvaluationContext) -> Decision:
        """
        Decide whether a structure is published

        :param structure: the structure
        :param context: current date and publication state of the other entities
        :return: the decision
        """
        return self._decide(structure, context).decision

    def publish(self, structure: StructureSource, context: EvaluationContext) -> Publication:
        """
        Decide whether a structure is published and prepare what will be converted

        :param structure: the structure
        :param context: current date and publication state of the other entities
        :return: the decision, with the public view if the structure is published
        """
        publication = self._decide(structure, context)
        if publication.view is None:
            return publication
        return Publication(
            publication.decision, self._prune_links(structure, publication.view, context)
        )

    def _decide(self, structure: StructureSource, context: EvaluationContext) -> Publication:
        refusal = self._check_core(structure)
        if refusal is None and not structure.external:
            refusal = self._check_conditions(structure, context)
        if refusal is not None:
            return Publication(refusal)
        try:
            view = self._build_view(structure)
        except Exception as error:  # pylint: disable=broad-exception-caught
            return Publication(Decision(False, INVALID_VIEW, _describe(error)))
        return Publication(Decision(True), view)

    def _check_core(self, structure: StructureSource) -> Optional[Decision]:
        if structure.external:
            has_rule = self._rules.view(EXTERNAL_STRUCTURE) is not None
        else:
            has_rule = bool(self._rules.conditions(STRUCTURE))
        if not has_rule:
            return Decision(False, NO_RULE)
        if structure_ref(structure) is None:
            return Decision(False, NO_PUBLIC_ID)
        return None

    def _check_conditions(
            self, structure: StructureSource, context: EvaluationContext
    ) -> Optional[Decision]:
        for rule in self._rules.conditions(STRUCTURE):
            try:
                passed = rule.check(structure, context)
                if not isinstance(passed, bool):
                    raise ContractError(f"the condition returned {type(passed).__name__}, not bool")
            except Exception as error:  # pylint: disable=broad-exception-caught
                return Decision(False, rule.identifier, _describe(error))
            if not passed:
                return Decision(False, rule.identifier)
        return None

    def _build_view(self, structure: StructureSource) -> PublicStructure:
        build = self._rules.view(EXTERNAL_STRUCTURE if structure.external else STRUCTURE)
        if build is None:
            raise ContractError("no public view is registered")
        view = build(structure)
        if not isinstance(view, PublicStructure):
            raise ContractError(f"the view returned {type(view).__name__}, not PublicStructure")
        # model_copy and model_construct skip validation: do it again on plain data
        view = PublicStructure.model_validate(view.model_dump(warnings=False))
        if view.ref != structure_ref(structure):
            raise ContractError("the view designates another structure")
        return view

    def _prune_links(
            self, structure: StructureSource, view: PublicStructure, context: EvaluationContext
    ) -> PublicStructure:
        """Keep only the links to published structures that the source holds."""
        targets = [link.target for link in (*structure.part_of, *structure.member_of)]
        allowed = {
            structure_ref(target) for target in targets if self._is_published(target, context)
        }
        return view.model_copy(update={
            "part_of": tuple(link for link in view.part_of if link.target in allowed),
            "member_of": tuple(link for link in view.member_of if link.target in allowed),
        })

    def _is_published(self, target: StructureIdentity, context: EvaluationContext) -> bool:
        if target.external:
            # A shared object is published because a published entity refers to it
            return self._rules.view(EXTERNAL_STRUCTURE) is not None
        return context.is_published(STRUCTURE, target.uid) is True


def _describe(error: Exception) -> str:
    """Describe an error without the values it holds, which may not be public."""
    if isinstance(error, ContractError):
        return str(error)
    if isinstance(error, ValidationError):
        details = "; ".join(
            f"{'.'.join(str(part) for part in item['loc'])}: {item['type']}"
            for item in error.errors(include_input=False, include_url=False)
        )
        return f"{type(error).__name__} ({details})"
    return type(error).__name__
