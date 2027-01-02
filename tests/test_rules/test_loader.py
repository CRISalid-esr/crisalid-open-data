import re
import sys
from types import ModuleType

import pytest
from loguru import logger

from app.config import get_app_settings
from app.rules.engine import RuleEngine
from app.rules.loader import load_rules
from app.rules.registry import Origin, RulesError
from tests.helpers import PARENT, TESTS, TODAY, context, engine, person, rules, structure


@pytest.fixture(name="logs")
def _logs():
    lines = []
    sink = logger.add(lines.append, format="{message}")
    yield lines
    logger.remove(sink)


def effective(rule_set):
    """The effective list, without functions"""
    return [(rule.identifier, rule.origin.value, rule.wording) for rule in rule_set.rules]


def test_defaults_apply_without_a_module(logs):
    rule_set = rules()
    assert [(rule.identifier, rule.origin) for rule in rule_set.rules] == [
        ("STRUCT-01", Origin.DEFAULT), ("PERS-01", Origin.DEFAULT)
    ]
    assert not logs


def test_every_default_condition_has_a_wording():
    assert all(rule.wording for rule in rules().rules)


def test_replace_and_add(logs):
    rule_set = rules("overriding")
    # The wording of a replaced condition no longer describes it: it is not kept
    assert effective(rule_set) == [
        ("STRUCT-01", "replaced", "Remplacée"),
        ("PERS-01", "default", rules().rules[1].wording),
        ("P1-STRUCT-10", "added", None),
        ("P1-STRUCT-11", "added", "Ajoutée"),
    ]
    assert len(logs) == 1 and "STRUCT-01" in logs[0] and "replaced" in logs[0]


def test_disable(logs):
    rule_set = rules("disabling")
    assert [item[:2] for item in effective(rule_set)] == [
        ("STRUCT-01", "disabled"), ("PERS-01", "default"), ("P1-STRUCT-10", "added")
    ]
    assert [rule.identifier for rule in rule_set.conditions("structure")] == ["P1-STRUCT-10"]
    assert len(logs) == 1 and "STRUCT-01" in logs[0] and "disabled" in logs[0]


def test_log_matches_the_effective_list(logs, monkeypatch):
    # There is only one default condition: add a second one to have both origins at once
    def two_defaults(registry):
        registry.condition("structure", "STRUCT-01")(lambda s, c: True)
        registry.condition("structure", "STRUCT-02")(lambda s, c: True)

    def register(registry):
        registry.disable("STRUCT-02")
        registry.condition("structure", "STRUCT-01")(lambda s, c: True)

    module = ModuleType("both_origins")
    module.register = register
    monkeypatch.setitem(sys.modules, "both_origins", module)
    monkeypatch.setattr("app.rules.loader.register_defaults", two_defaults)
    rule_set = load_rules(
        get_app_settings().model_copy(update={"rules_module": "both_origins"})
    )
    assert [line.strip() for line in logs] == [
        f"Default condition {rule.identifier}: {rule.origin.value}" for rule in rule_set.rules
    ]
    assert {rule.origin for rule in rule_set.rules} == {Origin.REPLACED, Origin.DISABLED}


def test_replaced_view(logs):
    unit = structure(descriptions=[{"value": "Text", "language": "en"}])
    assert engine().publish(unit, context()).view.descriptions
    logs.clear()
    assert engine("without_descriptions").publish(unit, context()).view.descriptions == ()
    assert len(logs) == 1 and "structure" in logs[0]


def test_discarded_defaults(logs):
    rule_set = rules(use_defaults=False)
    assert rule_set.rules == ()
    assert len(logs) == 1


@pytest.mark.parametrize("module, message", [
    ("invalid_disable", "STRUCT-99"),
    ("invalid_prefix", "STRUCT-99"),
    ("invalid_reserved", "CORE-STRUCT-01"),
    ("invalid_twice", "P1-STRUCT-10"),
    ("invalid_type", "structures"),
    ("invalid_view_type", "structures"),
    ("invalid_error", "invalid_error"),
    ("invalid_no_register", "register"),
    ("does_not_exist", "does_not_exist"),
])
def test_invalid_modules_are_refused(module, message):
    with pytest.raises(RulesError, match=message):
        rules(module)


@pytest.fixture(name="documented")
def _documented(monkeypatch):
    """Give a function that loads the rules of an example of the documentation, by position"""
    def load(position):
        text = (TESTS.parent / "docs/rules.md").read_text(encoding="utf-8")
        code = re.findall(r"```python\n(.*?)```", text, flags=re.DOTALL)[position]
        module = ModuleType("documented_example")
        exec(code, module.__dict__)  # pylint: disable=exec-used
        monkeypatch.setitem(sys.modules, "documented_example", module)
        return load_rules(
            get_app_settings().model_copy(update={"rules_module": "documented_example"})
        )
    return load


def test_documented_example(documented):
    rule_set = documented(0)
    assert [item[:2] for item in effective(rule_set)] == [
        ("STRUCT-01", "replaced"), ("PERS-01", "default"),
        ("P1-STRUCT-10", "added"), ("P1-PERS-10", "added"),
    ]
    assert all(rule.wording for rule in rule_set.rules)

    unit = {"target": PARENT | {"types": []}}
    subject = person(has_documents=True, employments=[
        {"target": PARENT | {"public_id": None, "types": []}, "position_code": "CDDA"},
        unit | {"position_code": "CDD"}, unit | {"position_code": "MCF", "end_date": TODAY},
    ])
    view = RuleEngine(rule_set).publish(subject, context()).view
    assert [link.position.value for link in view.employments] == ["CDD", "MCF"]
    assert not RuleEngine(rule_set).publish(person(has_documents=True), context()).view


def holder_of(code, **fields):
    """Build a person who only has a responsibility, with a label of its own"""
    return person(responsibilities=[{
        "target": PARENT | {"types": []},
        "position": {"generic_code": code, "labels": [{"value": "Direction", "language": "fr"}]},
        "labels": [{"value": "Free text", "language": "en"}],
    }], **fields)


def test_documented_view_without_free_text(documented):
    subject = holder_of("D30", has_documents=True)
    for rule_set, expected in ((rules(), "Free text"), (documented(1), "Direction")):
        [link] = RuleEngine(rule_set).publish(subject, context()).view.responsibilities
        assert [title.value for title in link.titles] == [expected]


def test_documented_condition_on_responsibilities(documented):
    rule_set = documented(2)
    assert [item[:2] for item in effective(rule_set)] == [
        ("STRUCT-01", "default"), ("PERS-01", "replaced"),
    ]
    assert all(rule.wording for rule in rule_set.rules)
    applied = RuleEngine(rule_set)
    assert applied.evaluate(holder_of("P50"), context()).published
    assert not applied.evaluate(holder_of("P50"), context(published=False)).published
    assert not applied.evaluate(holder_of("D30"), context()).published
    assert not applied.evaluate(person(), context()).published
    assert applied.evaluate(person(has_documents=True), context()).published
