import re

import pytest
from rdflib import DCTERMS, RDF, Graph, URIRef

from app.mapping import cerif
from app.mapping.iris import PublicIris
from app.mapping.structures import to_triples
from app.models.public.structure import (
    NationalStructureType,
    PublicStructure,
    StructureKind,
)
from app.rules.defaults.structures import structure_view
from tests.helpers import (
    PARENT_PUBLIC_ID,
    PUBLIC_ID,
    TESTS,
    assert_matches,
    structure,
)

IRIS = PublicIris("https://data.example.org")
PARENT_REF = {"scope": "structure", "identifier": PARENT_PUBLIC_ID}


def convert(**fields) -> Graph:
    """Convert a public view that has only the given fields"""
    ref = {"scope": "structure", "identifier": PUBLIC_ID}
    return to_triples(PublicStructure.model_validate({"ref": ref} | fields), IRIS)


def test_terms_exist_in_the_recorded_commit():
    lines = (TESTS / "data/cerif_core_terms.txt").read_text(encoding="utf-8").splitlines()
    assert cerif.CERIF_CORE_COMMIT in lines[0]
    assert cerif.TERMS
    assert {str(term).removeprefix(str(cerif.CERIF)) for term in cerif.TERMS} <= set(lines[1:])


def test_only_a_public_view_is_converted():
    with pytest.raises(TypeError):
        to_triples(structure(), IRIS)


def test_graph_has_the_iri_of_the_structure():
    assert convert().identifier == URIRef(f"https://data.example.org/structure/{PUBLIC_ID}")


def test_texts():
    graph = convert(
        names=[
            {"value": "Nom", "language": "fr"},
            {"value": "Name", "language": "en"},
            {"value": "Undetermined", "language": "und"},
            {"value": "Undetermined in the graph", "language": "ul"},
            {"value": "Invalid", "language": "not a language"},
            {"value": "Missing"},
            {"value": " ", "language": "fr"},
        ],
        acronyms=[{"value": "N", "language": "fr"}],
        descriptions=[
            {"value": "Une description.", "language": "fr"},
            {"value": "A description.", "language": "en-GB"},
        ],
    )
    assert_matches(graph, "structures/texts.ttl")


LOCAL_SCHEMES = [
    {"type": "rnsr", "value": "000000000A"},
    {"type": "uai", "value": "0000000X"},
    {"type": "idref", "value": "00000000X"},
    {"type": "siren", "value": "000000000"},
    {"type": "siret", "value": "00000000000000"},
    {"type": "scopus", "value": "00000000"},
]


@pytest.mark.parametrize("ror, isni, wikidata", [
    ("0abcdef12", "000000000000000X", "Q0"),
    ("https://ror.org/0abcdef12", "https://isni.org/isni/000000000000000X",
     "http://www.wikidata.org/entity/Q0"),
    ("ror.org/0abcdef12/", "0000 0000 0000 000X", "Q0"),
])
def test_identifiers(ror, isni, wikidata):
    graph = convert(identifiers=[
        {"type": "ror", "value": ror},
        {"type": "isni", "value": isni},
        {"type": "wikidata", "value": wikidata},
    ] + LOCAL_SCHEMES)
    assert_matches(graph, "structures/identifiers.ttl")


@pytest.mark.parametrize("scheme", ["ror", "isni", "wikidata"])
def test_malformed_identifier_is_left_out(scheme):
    assert_matches(
        convert(identifiers=[{"type": scheme, "value": "malformed"}]), "structures/no_link.ttl"
    )


@pytest.mark.parametrize("national_type, expected", [
    ("UMR", "structures/national_type_known.ttl"),
    (None, "structures/national_type_left_out.ttl"),
    ("UNHEARD-OF", "structures/national_type_left_out.ttl"),
])
def test_structure_types(national_type, expected):
    assert_matches(to_triples(structure_view(structure(national_type=national_type)), IRIS), expected)


@pytest.mark.parametrize("dates, expected", [
    ({}, "structures/inclusion.ttl"),
    ({"start_date": "2020-01-01"}, "structures/inclusion.ttl"),
    ({"end_date": "2020-01-01"}, "structures/no_link.ttl"),
    ({"end_date": "2999-01-01"}, "structures/no_link.ttl"),
])
def test_inclusions(dates, expected):
    assert_matches(convert(part_of=[{"target": PARENT_REF} | dates]), expected)


@pytest.mark.parametrize("fields, expected", [
    ({}, "structures/membership_bare.ttl"),
    ({"position": "main_supervision"}, "structures/membership_position.ttl"),
    ({"start_date": "2020-01-01", "end_date": "2023-12-31"}, "structures/membership_dates.ttl"),
    ({"start_date": "2020-01-01", "position": "main_supervision"},
     "structures/membership_start_and_position.ttl"),
])
def test_memberships(fields, expected):
    assert_matches(convert(member_of=[{"target": PARENT_REF} | fields]), expected)


def test_dcterms_type_is_the_only_property_outside_cerif_and_rdf():
    graph = convert(
        kind="team", national_type="TEAM",
        names=[{"value": "Nom", "language": "fr"}],
        acronyms=[{"value": "N"}],
        descriptions=[{"value": "D"}],
        identifiers=LOCAL_SCHEMES + [
            {"type": "ror", "value": "0abcdef12"},
            {"type": "isni", "value": "000000000000000X"},
            {"type": "wikidata", "value": "Q0"},
        ],
        part_of=[{"target": PARENT_REF}],
        member_of=[{"target": PARENT_REF, "position": "main_supervision",
                    "start_date": "2020-01-01", "end_date": "2023-12-31"}],
    )
    used = set(graph.predicates()) | {
        rdf_class for rdf_class in graph.objects(None, RDF.type)
    }
    # Every declared term is exercised, and nothing else but the two exceptions
    assert used == cerif.TERMS | {RDF.type, DCTERMS.type}


@pytest.mark.parametrize("codes", [StructureKind, NationalStructureType])
def test_type_codes_are_documented(codes):
    text = (TESTS.parent / "docs/structure-types.md").read_text(encoding="utf-8")
    documented = re.findall(r"^\| `(\w+)` \|", text, flags=re.MULTILINE)
    assert {item.value for item in codes} <= set(documented)
    assert len(documented) == len(StructureKind) + len(NationalStructureType)
