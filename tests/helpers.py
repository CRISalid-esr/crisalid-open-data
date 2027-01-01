"""
Builders of synthetic entities, and access to the test files
"""
import json
from datetime import date
from pathlib import Path

from rdflib import Graph
from rdflib.compare import graph_diff, isomorphic, to_isomorphic

from app.config import get_app_settings
from app.models.source.person import PersonSource
from app.models.source.structure import StructureSource
from app.rules.context import EvaluationContext
from app.rules.engine import RuleEngine
from app.rules.loader import load_rules

TESTS = Path(__file__).parent
TODAY = date(2026, 1, 1)
PUBLIC_ID = "11111111-1111-4111-8111-111111111111"
PARENT_PUBLIC_ID = "55555555-5555-4555-8555-555555555555"
PARENT = {"uid": "local-SECRET-PARENT", "public_id": PARENT_PUBLIC_ID, "external": False}
EXTERNAL = {"uid": "uai-0000000X", "external": True}


def structure(**fields) -> StructureSource:
    """Build an internal research unit, with the given fields replaced"""
    return StructureSource.model_validate({
        "uid": "local-SECRET",
        "public_id": PUBLIC_ID,
        "external": False,
        "types": ["OrganizationUnit", "Unit", "ResearchUnit"],
    } | fields)


def person(**fields) -> PersonSource:
    """Build an internal person without documents or links, with the given fields replaced"""
    return PersonSource.model_validate({
        "uid": "local-SECRET",
        "public_id": PUBLIC_ID,
        "external": False,
        "display_name": "Camille Exemple",
        "has_documents": False,
    } | fields)


def _load(file, model) -> dict:
    content = json.loads((TESTS / "fixtures" / file).read_text(encoding="utf-8"))
    return {item["uid"]: model.model_validate(item) for item in content}


def institution() -> dict:
    """Load the synthetic institution, by uid"""
    return _load("institution.json", StructureSource)


def people() -> dict:
    """Load the people of the synthetic institution, by uid"""
    return _load("people.json", PersonSource)


def context(published=True) -> EvaluationContext:
    """Build a context where every other structure is published, or none"""
    return EvaluationContext(today=TODAY, is_published=lambda _type, _uid: published)


def rules(module=None, use_defaults=True):
    """Load rules with a module of tests/rules_modules"""
    name = f"tests.rules_modules.{module}" if module else None
    return load_rules(get_app_settings().model_copy(
        update={"rules_module": name, "rules_use_defaults": use_defaults}
    ))


def engine(module=None, use_defaults=True) -> RuleEngine:
    """Build an engine with a module of tests/rules_modules"""
    return RuleEngine(rules(module, use_defaults))


def assert_matches(graph: Graph, expected_file: str) -> None:
    """Compare a graph with a file of tests/expected, whatever the blank node names"""
    expected = Graph().parse(TESTS / "expected" / expected_file, format="turtle")
    if not isomorphic(graph, expected):
        _, missing, unexpected = graph_diff(to_isomorphic(expected), to_isomorphic(graph))
        raise AssertionError(
            f"{expected_file}\nmissing:\n{missing.serialize()}\n"
            f"unexpected:\n{unexpected.serialize()}"
        )
