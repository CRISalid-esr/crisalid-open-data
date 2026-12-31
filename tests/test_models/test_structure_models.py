from datetime import date

import pytest
from pydantic import ValidationError

from app.models.public.structure import (
    PublicIdentifier,
    PublicStructure,
    StructureRef,
    StructureScope,
)
from tests.helpers import PUBLIC_ID, institution, structure

REF = {"scope": "structure", "identifier": PUBLIC_ID}


def test_source_fixture_loads():
    unit = institution()["local-SECRET-LAB"]
    assert unit.types == ("OrganizationUnit", "Unit", "ResearchUnit")
    assert unit.long_labels[0].language == "fr"
    assert {item.type for item in unit.identifiers} == {"local", "nns"}
    assert unit.member_of[0].start_date == date(2020, 1, 1)
    assert unit.member_of[1].target.external is True


def test_missing_external_flag_means_internal():
    assert structure(external=None).external is False


def test_local_identifier_is_refused():
    with pytest.raises(ValidationError):
        PublicIdentifier(type="local", value="SECRET")


@pytest.mark.parametrize("field", ["uid", "hal_collection"])
def test_uid_and_extra_fields_are_refused(field):
    assert PublicStructure.model_validate({"ref": REF})
    with pytest.raises(ValidationError):
        PublicStructure.model_validate({"ref": REF, field: "x"})


def test_internal_reference_accepts_only_a_public_id():
    with pytest.raises(ValidationError) as error:
        StructureRef(scope=StructureScope.INTERNAL, identifier="local-SECRET")
    assert "SECRET" not in error.value.errors(include_input=False)[0]["msg"]
