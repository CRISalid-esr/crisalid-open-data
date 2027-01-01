import pytest

from app.mapping.iris import (
    InvalidIriError,
    PublicIris,
    national_structure_type_iri,
    structure_type_iri,
)
from app.models.public.base import EntityKind, EntityRef
from app.models.public.structure import NationalStructureType, StructureKind
from app.rules.refs import person_ref, structure_ref
from tests.helpers import PUBLIC_ID, person, structure

BASE = "https://data.example.org"
IRIS = PublicIris(BASE)


def external(uid):
    """Reference to an external structure"""
    return EntityRef(kind=EntityKind.EXTERNAL_STRUCTURE, identifier=uid)


def test_internal_structure_uses_its_public_id():
    ref = structure_ref(structure())
    assert IRIS.build(ref) == f"{BASE}/structure/{PUBLIC_ID}"


def test_external_structure_uses_its_uid():
    ref = structure_ref(structure(uid="uai-0000000X", public_id=PUBLIC_ID, external=True))
    assert IRIS.build(ref) == f"{BASE}/external-structure/uai-0000000X"


@pytest.mark.parametrize("public_id", [None, "", "local-SECRET"])
def test_internal_structure_without_public_id_has_no_reference(public_id):
    assert structure_ref(structure(public_id=public_id)) is None


def test_internal_person_uses_their_public_id():
    assert IRIS.build(person_ref(person())) == f"{BASE}/person/{PUBLIC_ID}"


@pytest.mark.parametrize("fields", [
    {"public_id": None}, {"public_id": ""}, {"public_id": "local-SECRET"},
    {"external": True}, {"external": True, "public_id": None},
])
def test_person_without_a_reference(fields):
    assert person_ref(person(**fields)) is None


def test_trailing_slash_makes_no_difference():
    assert PublicIris(BASE + "/").build(external("a")) == IRIS.build(external("a"))


def test_type_iris_are_shared_and_do_not_collide():
    # The functions take no base: the IRIs cannot depend on the institution
    assert (national_structure_type_iri(NationalStructureType.UFR)
            == "https://crisalid.org/ns/national-structure-type/UFR")
    assert (structure_type_iri(StructureKind.TEAM)
            == "https://crisalid.org/ns/structure-type/team")
    assert (national_structure_type_iri(NationalStructureType.TEAM)
            == "https://crisalid.org/ns/national-structure-type/TEAM")


def test_identifiers_are_percent_encoded():
    assert (IRIS.build(external("http://example.org/a b"))
            == f"{BASE}/external-structure/http%3A%2F%2Fexample.org%2Fa%20b")


@pytest.mark.parametrize("ref", [
    structure_ref(structure()),
    person_ref(person()),
    external("uai-0000000X"),
    external("http://example.org/a b?c=d#é%20"),
])
def test_round_trip(ref):
    assert IRIS.parse(IRIS.build(ref)) == ref


@pytest.mark.parametrize("iri", [
    f"https://other.example.org/structure/{PUBLIC_ID}",
    f"https://data.example.org.evil.example/structure/{PUBLIC_ID}",
    f"structure/{PUBLIC_ID}",
    f"{BASE}/document/{PUBLIC_ID}",
    f"{BASE}/person/local-SECRET",
    f"{BASE}/external-person/{PUBLIC_ID}",
    f"{BASE}/structure/local-SECRET",
    f"{BASE}/structure/{PUBLIC_ID}/more",
    f"{BASE}/external-structure/",
    f"{BASE}/external-structure/a b",
    BASE,
    "https://crisalid.org/ns/structure-type/team",
])
def test_foreign_iris_are_rejected(iri):
    with pytest.raises(InvalidIriError):
        IRIS.parse(iri)
