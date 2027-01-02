import pytest

from app.config import get_app_settings
from app.mapping.conversion import CONVERSIONS, to_triples
from app.mapping.iris import PublicIris
from app.rules.entity_types import ENTITY_TYPES
from tests.helpers import context, engine, person, structure

IRIS = PublicIris(get_app_settings().public_base_iri)


def test_every_public_view_has_a_conversion():
    assert set(CONVERSIONS) == {item.public_model for item in ENTITY_TYPES.values()}


@pytest.mark.parametrize("entity, path", [
    (structure(), "structure"), (person(has_documents=True), "person"),
])
def test_choice_by_type(entity, path):
    view = engine().publish(entity, context()).view
    graph = to_triples(view, IRIS)
    assert str(graph.identifier) == f"https://data.example.org/{path}/{entity.public_id}"


@pytest.mark.parametrize("entity", [structure(), person(has_documents=True), None])
def test_only_public_views_are_converted(entity):
    with pytest.raises(TypeError):
        to_triples(entity, IRIS)
