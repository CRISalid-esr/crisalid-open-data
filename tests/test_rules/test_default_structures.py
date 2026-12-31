import pytest

from app.models.public.structure import PublicIdentifierType, StructureKind
from app.rules.defaults.structures import structure_view
from app.rules.engine import Decision
from tests.helpers import EXTERNAL, PARENT, context, engine, structure


@pytest.mark.parametrize("labels, kind", [
    (["Institution"], "institution"),
    (["InstitutionSubdivision"], "institution_subdivision"),
    (["DoctoralSchool"], "doctoral_school"),
    (["Unit", "ResearchUnit"], "research_unit"),
    (["Unit", "SupportUnit"], "support_unit"),
    (["Unit", "AdministrativeUnit"], "administrative_unit"),
    (["Unit", "TeachingUnit"], "teaching_unit"),
    (["UnitSubdivision"], "unit_subdivision"),
    (["Team"], "team"),
])
def test_known_kinds_are_published(labels, kind):
    publication = engine().publish(structure(types=["OrganizationUnit"] + labels), context())
    assert publication.decision == Decision(True)
    assert publication.view.kind is StructureKind(kind)


@pytest.mark.parametrize("labels", [
    ["OrganizationUnit", "Unit"], ["OrganizationUnit", "Unit", "NewUnit"], [],
    ["OrganizationUnit", "Unit", "ResearchUnit", "SupportUnit"],
])
def test_unknown_or_ambiguous_kinds_are_not_published(labels):
    assert engine().evaluate(structure(types=labels), context()) == Decision(False, "STRUCT-01")


def test_external_structure_goes_through_no_condition():
    publication = engine().publish(structure(**EXTERNAL, types=["NewKind"]), context())
    assert publication.decision == Decision(True)
    assert publication.view.kind is None


def test_only_public_identifiers_are_kept():
    view = structure_view(structure(identifiers=[
        {"type": "local", "value": "SECRET"},
        {"type": "unheard-of", "value": "1"},
        {"type": "hal", "value": "2"},
        {"type": "ror", "value": "0abcdef12"},
        {"type": "nns", "value": "000000000A"},
    ]))
    assert [(item.type, item.value) for item in view.identifiers] == [
        (PublicIdentifierType.ROR, "0abcdef12"), (PublicIdentifierType.RNSR, "000000000A")
    ]


def test_view_holds_no_local_data():
    view = structure_view(structure(
        identifiers=[{"type": "local", "value": "SECRET"}],
        part_of=[{"target": PARENT}, {"target": PARENT | {"public_id": None}}],
    ))
    assert len(view.part_of) == 1
    assert "SECRET" not in view.model_dump_json()
