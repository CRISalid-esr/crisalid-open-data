from datetime import date

import pytest
from pydantic import ValidationError

from app.models.public.person import (
    PublicEmployment,
    PublicPerson,
    PublicPersonIdentifier,
    PublicPersonName,
    PublicResponsibility,
    ResponsibilityCode,
)
from app.models.source.person import PersonSource
from tests.helpers import PARENT, PUBLIC_ID, people, person

REF = {"kind": "person", "identifier": PUBLIC_ID}
UNIT = {"kind": "structure", "identifier": PUBLIC_ID}
CODES = [
    "P00", "P10", "P50", "P51", "P70", "P71", "D30", "D35", "J60", "F10", "J61", "R00", "R40", "H40",
]
VIEW = {"ref": REF, "name": {"display_name": {"value": "Camille Exemple"}}}


def test_source_fixture_loads():
    member = people()["local-SECRET-MEMBER"]
    assert member.has_documents is False and member.external is False
    assert member.names[0].last_names[0].language == "fr"
    assert member.memberships[0].start_date == date(2020, 1, 1)
    assert "ResearchUnit" in member.memberships[0].target.types
    assert member.employments[0].position_code == "MCF"


@pytest.mark.parametrize("missing", ["left out", None])
def test_missing_has_documents_is_an_error(missing):
    fields = person().model_dump() | {"has_documents": missing}
    if missing:
        del fields["has_documents"]
    with pytest.raises(ValidationError):
        PersonSource.model_validate(fields)


@pytest.mark.parametrize("field", ["memberships", "employments", "responsibilities"])
def test_missing_labels_of_a_target_are_an_error(field):
    link = {"position": {"generic_code": "D30"}} if field == "responsibilities" else {}
    assert person(**{field: [{"target": PARENT | {"types": []}} | link]})
    with pytest.raises(ValidationError):
        person(**{field: [{"target": PARENT} | link]})


def test_dates_and_labels_of_a_responsibility_are_optional():
    fields = {"target": PARENT | {"types": []}, "position": {"generic_code": "D30"}}
    [bare] = person(responsibilities=[fields]).responsibilities
    assert (bare.start_date, bare.end_date, bare.labels, bare.position.labels) == (None, None, (), ())
    label = {"value": "Directrice", "language": "fr"}
    [full] = person(responsibilities=[fields | {
        "start_date": "2019-09-01", "end_date": "2023-08-31", "labels": [label],
        "position": {"generic_code": "D30", "labels": [label]},
    }]).responsibilities
    assert (full.start_date, full.end_date) == (date(2019, 9, 1), date(2023, 8, 31))
    assert full.labels == full.position.labels and full.labels[0].value == "Directrice"


@pytest.mark.parametrize("missing", ["target", "position"])
def test_incomplete_responsibility_is_an_error(missing):
    fields = {"target": PARENT | {"types": []}, "position": {"generic_code": "D30"}}
    del fields[missing]
    with pytest.raises(ValidationError):
        person(responsibilities=[fields])


@pytest.mark.parametrize("name", ["eppn", "local", "oscar", "ror"])
def test_other_identifiers_are_refused(name):
    assert PublicPersonIdentifier(type="orcid", value="1")
    with pytest.raises(ValidationError):
        PublicPersonIdentifier(type=name, value="SECRET")


@pytest.mark.parametrize("field", ["uid", "name_variants"])
def test_uid_and_extra_fields_are_refused(field):
    assert PublicPerson.model_validate(VIEW)
    with pytest.raises(ValidationError):
        PublicPerson.model_validate(VIEW | {field: "x"})


def test_unknown_position_is_refused():
    assert PublicEmployment(target=UNIT, position="CDD")
    with pytest.raises(ValidationError):
        PublicEmployment(target=UNIT, position="UNHEARD-OF")


def test_responsibility_codes():
    assert [item.value for item in ResponsibilityCode] == CODES
    for code in CODES:
        assert PublicResponsibility(target=UNIT, code=code).code.value == code


@pytest.mark.parametrize("fields", [
    {"code": "TECH_ADMIN"}, {"code": "FUNC_ADMIN"}, {"code": "UNHEARD-OF"}, {"code": None}, {},
    {"code": "D30", "local_code": "DIR_LABO"}, {"code": "D30", "uid": "x"},
])
def test_other_responsibilities_are_refused(fields):
    with pytest.raises(ValidationError):
        PublicResponsibility.model_validate({"target": UNIT} | fields)


@pytest.mark.parametrize("fields", [
    {}, {"display_name": {"value": " "}},
    {"first_names": [{"value": ""}], "family_names": [{"value": "\t"}]},
])
def test_blank_name_is_refused(fields):
    with pytest.raises(ValidationError):
        PublicPersonName.model_validate(fields)


@pytest.mark.parametrize("field", ["memberships", "employments", "responsibilities"])
def test_link_to_a_person_is_refused(field):
    link = {"code": "D30"} if field == "responsibilities" else {}
    assert PublicPerson.model_validate(VIEW | {field: [{"target": UNIT} | link]})
    with pytest.raises(ValidationError):
        PublicPerson.model_validate(VIEW | {field: [{"target": REF} | link]})


def test_reference_to_a_structure_is_refused():
    with pytest.raises(ValidationError):
        PublicPerson.model_validate(VIEW | {"ref": UNIT})
