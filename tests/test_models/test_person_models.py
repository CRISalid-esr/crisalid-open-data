from datetime import date

import pytest
from pydantic import ValidationError

from app.models.public.person import (
    PublicEmployment,
    PublicPerson,
    PublicPersonIdentifier,
    PublicPersonName,
)
from app.models.source.person import PersonSource
from tests.helpers import PARENT, PUBLIC_ID, people, person

REF = {"kind": "person", "identifier": PUBLIC_ID}
UNIT = {"kind": "structure", "identifier": PUBLIC_ID}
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


@pytest.mark.parametrize("field", ["memberships", "employments"])
def test_missing_labels_of_a_target_are_an_error(field):
    with pytest.raises(ValidationError):
        person(**{field: [{"target": PARENT}]})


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


@pytest.mark.parametrize("fields", [
    {}, {"display_name": {"value": " "}},
    {"first_names": [{"value": ""}], "family_names": [{"value": "\t"}]},
])
def test_blank_name_is_refused(fields):
    with pytest.raises(ValidationError):
        PublicPersonName.model_validate(fields)


@pytest.mark.parametrize("field", ["memberships", "employments"])
def test_link_to_a_person_is_refused(field):
    assert PublicPerson.model_validate(VIEW | {field: [{"target": UNIT}]})
    with pytest.raises(ValidationError):
        PublicPerson.model_validate(VIEW | {field: [{"target": REF}]})


def test_reference_to_a_structure_is_refused():
    with pytest.raises(ValidationError):
        PublicPerson.model_validate(VIEW | {"ref": UNIT})
