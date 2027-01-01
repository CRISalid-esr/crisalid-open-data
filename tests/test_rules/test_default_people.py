import pytest

from app.models.public.person import PositionCode
from app.rules.defaults.people import CONTRACT_CODES, person_view
from app.rules.engine import EXTERNAL, INVALID_VIEW, NO_PUBLIC_ID, NO_RULE, Decision
from app.rules.registry import RESERVED_PREFIX
from tests.helpers import EXTERNAL as EXTERNAL_TARGET
from tests.helpers import PARENT, PARENT_PUBLIC_ID, context, engine, person

REFUSED = Decision(False, "PERS-01")


def member_of(*labels, **fields):
    """Build a link to a structure that has the given labels"""
    return {"target": PARENT | {"types": ["OrganizationUnit", *labels]}} | fields


RESEARCH_UNIT = member_of("Unit", "ResearchUnit")
DOCTORAL_SCHOOL = member_of("DoctoralSchool")
ADMINISTRATIVE_UNIT = member_of("Unit", "AdministrativeUnit")


def name(first, last):
    """Build a structured name"""
    return {"first_names": [{"value": first, "language": "fr"}],
            "last_names": [{"value": last, "language": "fr"}]}


def decide(published=True, **fields):
    """Apply the default rules to a person"""
    return engine().evaluate(person(**fields), context(published))


def test_person_with_a_document():
    assert decide(has_documents=True, memberships=[DOCTORAL_SCHOOL]) == Decision(True)
    # No structure is needed, published or not
    assert decide(published=False, has_documents=True) == Decision(True)


@pytest.mark.parametrize("memberships, expected", [
    ([RESEARCH_UNIT], Decision(True)),
    ([ADMINISTRATIVE_UNIT, RESEARCH_UNIT], Decision(True)),
    ([RESEARCH_UNIT, DOCTORAL_SCHOOL], REFUSED),
    ([DOCTORAL_SCHOOL, RESEARCH_UNIT], REFUSED),
    ([ADMINISTRATIVE_UNIT], REFUSED),
    ([], REFUSED),
    # One label of a doctoral school excludes, but a research unit must be nothing else
    ([RESEARCH_UNIT, member_of("DoctoralSchool", "Team")], REFUSED),
    ([member_of("ResearchUnit", "Team")], REFUSED),
])
def test_person_without_documents(memberships, expected):
    assert decide(memberships=memberships) == expected


def test_research_unit_that_is_not_published():
    assert decide(published=False, memberships=[RESEARCH_UNIT]) == REFUSED


def test_doctoral_school_that_is_not_published():
    """The research unit is published, and the doctoral school is not"""
    school = {"target": DOCTORAL_SCHOOL["target"] | {"uid": "local-SECRET-ED"}}
    published = context()
    evaluation = type(published)(
        published.today, lambda _type, uid: uid != "local-SECRET-ED"
    )
    subject = person(memberships=[RESEARCH_UNIT, school])
    assert engine().evaluate(subject, evaluation) == REFUSED


@pytest.mark.parametrize("dates", [{"end_date": "2000-12-31"}, {"start_date": "2999-01-01"}])
def test_dates_are_ignored(dates):
    assert decide(memberships=[RESEARCH_UNIT | dates]) == Decision(True)
    assert decide(memberships=[RESEARCH_UNIT, DOCTORAL_SCHOOL | dates]) == REFUSED


def test_employment_is_not_a_membership():
    assert decide(employments=[RESEARCH_UNIT]) == REFUSED


@pytest.mark.parametrize("module, use_defaults", [
    (None, True), ("open_to_external_people", True), (None, False)
])
def test_external_person_is_never_published(module, use_defaults):
    subject = person(external=True, has_documents=True)
    publication = engine(module, use_defaults).publish(subject, context())
    assert publication.decision == Decision(False, EXTERNAL) and publication.view is None
    assert EXTERNAL.startswith(RESERVED_PREFIX)


@pytest.mark.parametrize("public_id", [None, "local-SECRET"])
def test_person_without_public_id(public_id):
    assert decide(public_id=public_id, has_documents=True) == Decision(False, NO_PUBLIC_ID)


def test_discarded_defaults():
    assert engine(use_defaults=False).evaluate(
        person(has_documents=True), context()
    ) == Decision(False, NO_RULE)


@pytest.mark.parametrize("names, expected", [
    ([], ([], [])),
    ([name("Camille", "Exemple")], (["Camille"], ["Exemple"])),
    ([name("Camille", "Exemple"), name("Camille", "Ancien")], ([], [])),
])
def test_structured_names(names, expected):
    view = person_view(person(names=names)).name
    assert view.display_name.value == "Camille Exemple"
    assert ([item.value for item in view.first_names],
            [item.value for item in view.family_names]) == expected


def test_missing_display_name():
    view = person_view(person(display_name=None, names=[name("Camille", "Exemple")])).name
    assert view.display_name is None and view.family_names[0].value == "Exemple"


@pytest.mark.parametrize("display_name", [None, "", " "])
@pytest.mark.parametrize("names", [[], [name("Camille", "Exemple"), name("Camille", "Ancien")]])
def test_no_usable_name(display_name, names):
    decision = decide(has_documents=True, display_name=display_name, names=names)
    assert (decision.published, decision.failed_condition) == (False, INVALID_VIEW)


def test_only_public_identifiers_are_kept():
    public = ["orcid", "idref", "idhals", "idhali", "scopus"]
    view = person_view(person(identifiers=[
        {"type": item, "value": "1"}
        for item in ("eppn", "local", "oscar", "ror", "unheard-of", *public)
    ]))
    assert [item.type.value for item in view.identifiers] == public


@pytest.mark.parametrize("code, expected", [
    ("MCF", PositionCode.MCF), ("Post-doc", PositionCode.POST_DOC), ("UNHEARD-OF", None),
    (None, None), *((item.value, None) for item in CONTRACT_CODES),
])
def test_position_codes(code, expected):
    [employment] = person_view(
        person(employments=[RESEARCH_UNIT | {"position_code": code}])
    ).employments
    assert employment.position is expected


def test_contract_codes():
    assert {item.value for item in CONTRACT_CODES} == {"CDD", "CDDA", "CDDB", "CDDC", "Stag"}
    subject = person(has_documents=True, employments=[
        RESEARCH_UNIT | {"position_code": code} for code in ("CDD", "MCF", "UNHEARD-OF")
    ])
    view = engine("publishing_contracts").publish(subject, context()).view
    assert [item.position for item in view.employments] == [
        PositionCode.CDD, PositionCode.MCF, None
    ]


def test_view_holds_no_local_data():
    view = person_view(person(
        identifiers=[{"type": "eppn", "value": "SECRET"}, {"type": "local", "value": "SECRET"}],
        memberships=[RESEARCH_UNIT],
        employments=[{"target": RESEARCH_UNIT["target"] | {"public_id": None}}],
    ))
    assert len(view.memberships) == 1 and view.employments == ()
    assert "SECRET" not in view.model_dump_json()


@pytest.mark.parametrize("module", ["leaking_person_view", "name_variants"])
def test_custom_view_that_leaks(module):
    subject = person(has_documents=True, identifiers=[{"type": "eppn", "value": "SECRET"}])
    publication = engine(module).publish(subject, context())
    assert publication.view is None
    assert publication.decision.failed_condition == INVALID_VIEW
    assert "SECRET" not in publication.decision.error


def test_custom_view_cannot_turn_a_membership_into_an_employment():
    employer = {"target": EXTERNAL_TARGET | {"types": []}}
    subject = person(
        has_documents=True, memberships=[RESEARCH_UNIT, employer], employments=[employer]
    )
    view = engine("inventing_employments").publish(subject, context()).view
    # The employer stays: the source does hold this employment
    assert [link.target.identifier for link in view.employments] == ["uai-0000000X"]


@pytest.mark.parametrize("module", [None, "forged_person_links"])
@pytest.mark.parametrize("published, expected", [(True, [PARENT_PUBLIC_ID]), (False, [])])
def test_links_to_unpublished_structures_are_pruned(module, published, expected):
    subject = person(
        has_documents=True, memberships=[RESEARCH_UNIT], employments=[RESEARCH_UNIT]
    )
    view = engine(module).publish(subject, context(published)).view
    for links in (view.memberships, view.employments):
        assert [link.target.identifier for link in links] == expected
