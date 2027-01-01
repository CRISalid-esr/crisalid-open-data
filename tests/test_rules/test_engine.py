import pytest

from app.models.public.base import EntityRef
from app.rules.context import EvaluationContext
from app.rules.engine import INVALID_VIEW, NO_PUBLIC_ID, NO_RULE, Decision
from app.rules.entity_types import EXTERNAL_STRUCTURE
from app.rules.registry import RESERVED_PREFIX
from tests.helpers import (
    EXTERNAL, PARENT, PARENT_PUBLIC_ID, TODAY, context, engine, structure
)

LABEL = [{"value": "Nom", "language": "fr"}]


@pytest.mark.parametrize("module, use_defaults", [(None, False), ("disabling_only", True)])
def test_no_condition_means_not_published(module, use_defaults):
    decision = engine(module, use_defaults).evaluate(structure(), context())
    assert decision == Decision(False, NO_RULE)


def test_external_structure_without_a_view_is_not_published():
    decision = engine(use_defaults=False).evaluate(structure(**EXTERNAL), context())
    assert decision == Decision(False, NO_RULE)


@pytest.mark.parametrize("public_id", [None, "local-SECRET"])
def test_internal_structure_without_public_id_is_not_published(public_id):
    publication = engine().publish(structure(public_id=public_id), context())
    assert publication.decision == Decision(False, NO_PUBLIC_ID)
    assert publication.view is None


def test_reserved_identifiers():
    assert all(item.startswith(RESERVED_PREFIX) for item in (NO_RULE, NO_PUBLIC_ID, INVALID_VIEW))


def test_error_in_a_condition():
    decision = engine("failing_conditions").evaluate(structure(national_type="UMR"), context())
    # The message of the error is left out, since it may hold data that is not public
    assert decision == Decision(False, "P1-STRUCT-10", "RuntimeError")


def test_condition_that_returns_nothing():
    decision = engine("failing_conditions").evaluate(structure(), context())
    assert decision.failed_condition == "P1-STRUCT-11"
    assert "NoneType" in decision.error


def test_first_failing_condition_is_given():
    rule_engine = engine("overriding")
    assert rule_engine.evaluate(structure(national_type="UMR"), context()) == Decision(
        False, "P1-STRUCT-10"
    )
    assert rule_engine.evaluate(structure(), context()) == Decision(False, "P1-STRUCT-11")
    assert rule_engine.evaluate(structure(long_labels=LABEL), context()) == Decision(True)


def test_same_input_same_decision():
    rule_engine, unit, same_context = engine("overriding"), structure(), context()
    assert rule_engine.evaluate(unit, same_context) == rule_engine.evaluate(unit, same_context)


@pytest.mark.parametrize("module", ["leaking_view", "wrong_view"])
def test_invalid_view_is_not_published(module):
    unit = structure(identifiers=[{"type": "local", "value": "SECRET"}])
    publication = engine(module).publish(unit, context())
    assert publication.view is None
    assert publication.decision.failed_condition == INVALID_VIEW
    assert "SECRET" not in publication.decision.error


def test_links_to_unpublished_structures_are_pruned():
    unit = structure(
        part_of=[{"target": PARENT}],
        member_of=[{"target": PARENT}, {"target": EXTERNAL}],
    )
    kept = engine().publish(unit, context(published=True)).view
    assert len(kept.part_of) == 1 and len(kept.member_of) == 2
    pruned = engine().publish(unit, context(published=False)).view
    assert pruned.part_of == ()
    assert pruned.member_of == ()


def test_link_to_an_external_structure_whose_view_fails_is_pruned():
    unit = structure(member_of=[{"target": PARENT}, {"target": EXTERNAL}])
    rule_engine = engine("failing_external_view")
    external = structure(**EXTERNAL)
    assert rule_engine.evaluate(external, context()).failed_condition == INVALID_VIEW

    def is_published(entity_type, uid):
        if entity_type == EXTERNAL_STRUCTURE:
            assert uid == external.uid
            return rule_engine.evaluate(external, context()).published
        return True

    evaluation = EvaluationContext(today=TODAY, is_published=is_published)
    publication = rule_engine.publish(unit, evaluation)
    assert publication.decision.published
    assert [link.target for link in publication.view.member_of] == [
        EntityRef(kind="structure", identifier=PARENT_PUBLIC_ID)
    ]


@pytest.mark.parametrize("published, expected", [(True, [PARENT_PUBLIC_ID]), (False, [])])
def test_custom_view_cannot_keep_a_forbidden_link(published, expected):
    unit = structure(part_of=[{"target": PARENT}])
    view = engine("forged_links").publish(unit, context(published)).view
    assert [link.target.identifier for link in view.part_of] == expected


def test_custom_view_may_present_an_inclusion_as_a_membership():
    view = engine("moving_links").publish(structure(part_of=[{"target": PARENT}]), context()).view
    assert view.part_of == ()
    assert [link.target.identifier for link in view.member_of] == [PARENT_PUBLIC_ID]
