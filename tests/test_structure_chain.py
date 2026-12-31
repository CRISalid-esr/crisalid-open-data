"""
The whole chain, from source fixtures to triples, on a synthetic institution
"""
import pytest

from app.config import get_app_settings
from app.mapping import cerif
from app.mapping.iris import PublicIris
from app.mapping.structures import to_triples
from app.rules.context import EvaluationContext
from tests.helpers import PARENT_PUBLIC_ID, TODAY, assert_matches, engine, institution, structure

EXPECTED = {
    "local-SECRET-UNIV": "university",
    "local-SECRET-ADMIN": "administrative_unit",
    "local-SECRET-ED": "doctoral_school",
    "local-SECRET-SUPPORT": "support_unit",
    "local-SECRET-LAB": "research_unit",
    "local-SECRET-TEAM": "team",
    "uai-0000000X": "external_institution",
}
SUPPORT_IRI = "https://data.example.org/structure/44444444-4444-4444-8444-444444444444"


def convert_all(structures, module=None):
    """Decide and convert every structure, and return the graphs of the published ones"""
    rule_engine = engine(module)

    def is_published(_entity_type, uid):
        return uid in structures and rule_engine.evaluate(structures[uid], context).published

    context = EvaluationContext(today=TODAY, is_published=is_published)
    iris = PublicIris(get_app_settings().public_base_iri)
    publications = {uid: rule_engine.publish(item, context) for uid, item in structures.items()}
    return {uid: to_triples(item.view, iris) for uid, item in publications.items() if item.view}


@pytest.mark.parametrize("uid, expected", EXPECTED.items())
def test_default_rules(uid, expected):
    # The doctoral school keeps its parent, an administrative unit
    assert_matches(convert_all(institution())[uid], f"institution/{expected}.ttl")


def test_excluded_support_units():
    graphs = convert_all(institution(), "without_support_units")
    assert set(graphs) == set(EXPECTED) - {"local-SECRET-SUPPORT"}
    for uid, graph in graphs.items():
        assert SUPPORT_IRI not in graph.serialize(format="nt")
        name = EXPECTED[uid]
        if name == "research_unit":
            name = "research_unit_without_support_unit"
        assert_matches(graph, f"institution/{name}.ttl")


def test_no_attachment_to_a_more_distant_ancestor():
    structures = institution()
    support = structures["local-SECRET-SUPPORT"]
    admin = structure(
        uid="local-SECRET-SUB", public_id=PARENT_PUBLIC_ID,
        types=["OrganizationUnit", "Unit", "AdministrativeUnit"],
        part_of=[{"target": {"uid": support.uid, "public_id": support.public_id}}],
    )
    structures = {
        item.uid: item for item in (structures["local-SECRET-UNIV"], support, admin)
    }
    graph = convert_all(structures, "without_support_units")[admin.uid]
    assert "isPartOf" not in graph.serialize(format="nt")


def test_no_local_data_in_the_triples():
    structures = institution()
    graphs = convert_all(structures)
    secrets = {item.uid for item in structures.values() if not item.external} | {
        identifier.value for item in structures.values()
        for identifier in item.identifiers if identifier.type == "local"
    }
    assert len(secrets) == 12
    for graph in graphs.values():
        text = graph.serialize(format="nt")
        assert not [secret for secret in secrets if secret in text]


def test_acronym_equal_to_a_local_identifier():
    unit = structure(
        short_labels=[{"value": "ZZ", "language": "fr"}],
        identifiers=[{"type": "local", "value": "ZZ"}],
    )
    graph = convert_all({unit.uid: unit})[unit.uid]
    holders = [predicate for _, predicate, value in graph if "ZZ" in value]
    assert holders == [cerif.ACRONYM]
