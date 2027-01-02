import pytest
from rdflib import Graph, URIRef

from app.mapping.iris import PublicIris
from app.mapping.people import to_triples
from app.models.public.person import PublicPerson
from tests.helpers import (
    PARENT,
    PARENT_PUBLIC_ID,
    PUBLIC_ID,
    assert_matches,
    context,
    engine,
    person,
)

IRIS = PublicIris("https://data.example.org")
UNIT_REF = {"kind": "structure", "identifier": PARENT_PUBLIC_ID}
EXTERNAL_REF = {"kind": "external-structure", "identifier": "uai-0000000X"}
DATES = {"start_date": "2020-01-01", "end_date": "2023-12-31"}
ORCID = {"type": "orcid", "value": "0000-0002-1825-0097"}
LOCAL_SCHEMES = [
    {"type": "idref", "value": "00000000X"},
    {"type": "idhals", "value": "prenom-nom"},
    {"type": "idhali", "value": "0"},
    {"type": "scopus", "value": "00000000"},
]


def convert(**fields) -> Graph:
    """Convert a public view that has only a display name and the given fields"""
    return to_triples(PublicPerson.model_validate({
        "ref": {"kind": "person", "identifier": PUBLIC_ID},
        "name": {"display_name": {"value": "Camille Exemple"}},
    } | fields), IRIS)


def test_only_a_public_view_is_converted():
    with pytest.raises(TypeError):
        to_triples(person(), IRIS)


def test_graph_has_the_iri_of_the_person():
    graph = convert()
    assert graph.identifier == URIRef(f"https://data.example.org/person/{PUBLIC_ID}")
    assert_matches(graph, "people/bare.ttl")


@pytest.mark.parametrize("language", [None, "und", "ul", "not a language"])
def test_display_name_without_a_valid_language(language):
    display_name = {"value": "Camille Exemple", "language": language}
    assert_matches(convert(name={"display_name": display_name}), "people/bare.ttl")


def test_full_name():
    graph = convert(name={
        "display_name": {"value": "Camille Exemple"},
        "first_names": [
            {"value": "Camille", "language": "fr"}, {"value": "Undetermined", "language": "ul"},
            {"value": "Invalid", "language": "not a language"}, {"value": " ", "language": "fr"},
        ],
        "family_names": [{"value": "Exemple", "language": "fr"}, {"value": "Missing"}],
    })
    assert_matches(graph, "people/name.ttl")


def test_name_without_a_display_name():
    graph = convert(name={
        "first_names": [{"value": "Camille", "language": "fr"}],
        "family_names": [{"value": "Exemple", "language": "fr"}],
    })
    assert_matches(graph, "people/name_without_display_name.ttl")


@pytest.mark.parametrize("value", [
    "0000-0002-1825-0097", "https://orcid.org/0000-0002-1825-0097",
    "http://orcid.org/0000-0002-1825-0097/", " 0000-0002-1825-0097 ",
])
def test_orcid(value):
    graph = convert(identifiers=[{"type": "orcid", "value": value}])
    assert_matches(graph, "people/orcid.ttl")


@pytest.mark.parametrize("value", [
    "malformed", "0000000218250097", "0000-0002-1825-009", "0000-0002-1825-00970",
    "https://orcid.org/", "9999-0002-1825-0097",
])
def test_malformed_orcid_is_left_out(value):
    assert_matches(convert(identifiers=[{"type": "orcid", "value": value}]), "people/bare.ttl")


def test_other_identifiers():
    assert_matches(convert(identifiers=LOCAL_SCHEMES), "people/local_identifiers.ttl")


@pytest.mark.parametrize("field, expected", [
    ("memberships", "people/membership"), ("employments", "people/employment"),
])
def test_dates_of_links(field, expected):
    assert_matches(convert(**{field: [{"target": UNIT_REF}]}), f"{expected}_bare.ttl")
    assert_matches(convert(**{field: [{"target": UNIT_REF} | DATES]}), f"{expected}_dates.ttl")


@pytest.mark.parametrize("fields, expected", [
    ({"position": "MCF"}, "people/employment_position.ttl"),
    ({"position": "MCF", "start_date": "2020-01-01"},
     "people/employment_start_and_position.ttl"),
    ({"target": EXTERNAL_REF}, "people/employment_external.ttl"),
])
def test_employments(fields, expected):
    assert_matches(convert(employments=[{"target": UNIT_REF} | fields]), expected)


@pytest.mark.parametrize("field, expected", [
    ("memberships", "people/membership_dates.ttl"),
    ("employments", "people/employment_dates.ttl"),
])
def test_identical_links_are_written_once(field, expected):
    assert_matches(convert(**{field: [{"target": UNIT_REF} | DATES] * 2}), expected)


RESPONSIBILITY = {"target": UNIT_REF, "code": "D30"}
TITLES = [
    {"value": "Directeur·rice de laboratoire", "language": "fr"},
    {"value": "Laboratory director", "language": "en"},
]
EARLIER = {"start_date": "2010-01-01", "end_date": "2013-12-31"}


@pytest.mark.parametrize("links, expected", [
    ([{}], "bare"),
    ([DATES], "dates"),
    ([{"start_date": "2020-01-01"}], "start"),
    ([{"titles": TITLES}], "titles"),
    ([{"titles": [{"value": " ", "language": "fr"}]}], "bare"),
    ([DATES, EARLIER], "two_periods"),
    # Identical ones, whatever the order of their titles
    ([DATES, DATES], "dates"),
    ([{"titles": TITLES}, {"titles": TITLES[::-1]}], "titles"),
])
def test_responsibilities(links, expected):
    graph = convert(responsibilities=[RESPONSIBILITY | fields for fields in links])
    assert_matches(graph, f"people/responsibility_{expected}.ttl")


def test_local_code_of_a_responsibility_is_not_written():
    subject = person(has_documents=True, responsibilities=[{
        "uid": "SECRET-UID", "source": "SECRET-SOURCE",
        "target": PARENT | {"types": []}, "labels": [],
        "position": {
            "code": "D30/DIR_LABO", "generic_code": "D30", "local_code": "DIR_LABO",
            "category": "SECRET-CATEGORY", "labels": TITLES,
        },
    }])
    graph = to_triples(engine().publish(subject, context()).view, IRIS)
    assert_matches(graph, "people/responsibility_titles.ttl")
    content = graph.serialize(format="nt")
    assert "DIR_LABO" not in content and "SECRET" not in content
