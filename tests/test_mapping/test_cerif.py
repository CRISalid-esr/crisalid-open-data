from rdflib import DCTERMS, RDF

from app.mapping import cerif
from tests.helpers import TESTS
from tests.test_mapping import test_people, test_structures
from tests.test_mapping.test_structures import LOCAL_SCHEMES, PARENT_REF

DATES = {"start_date": "2020-01-01", "end_date": "2023-12-31"}


def recorded_terms():
    """Read the terms that CERIF defines at the recorded commit"""
    lines = (TESTS / "data/cerif_core_terms.txt").read_text(encoding="utf-8").splitlines()
    assert cerif.CERIF_CORE_COMMIT in lines[0]
    return {cerif.CERIF[line] for line in lines[1:]}


def test_terms_exist_in_the_recorded_commit():
    assert cerif.PROVISIONAL_TERMS < cerif.TERMS
    assert cerif.TERMS - cerif.PROVISIONAL_TERMS <= recorded_terms()


def test_provisional_terms_do_not_exist_yet():
    """If this fails, CERIF has gained the term: review its use, then declare it as the others"""
    assert cerif.PROVISIONAL_TERMS and not cerif.PROVISIONAL_TERMS & recorded_terms()


def test_dcterms_type_is_the_only_property_outside_cerif_and_rdf():
    structure = test_structures.convert(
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
        member_of=[{"target": PARENT_REF, "position": "main_supervision"} | DATES],
    )
    person = test_people.convert(
        name={
            "display_name": {"value": "Camille Exemple"},
            "first_names": [{"value": "Camille"}], "family_names": [{"value": "Exemple"}],
        },
        identifiers=test_people.LOCAL_SCHEMES + [test_people.ORCID],
        memberships=[{"target": PARENT_REF} | DATES],
        employments=[{"target": PARENT_REF, "position": "MCF"} | DATES],
        responsibilities=[
            {"target": PARENT_REF, "code": "D30", "titles": [{"value": "Directrice"}]} | DATES
        ],
    )
    used = {
        term for graph in (structure, person)
        for term in (*graph.predicates(), *graph.objects(None, RDF.type))
    }
    # Every declared term is exercised, and nothing else but the two exceptions
    assert used == cerif.TERMS | {RDF.type, DCTERMS.type}
