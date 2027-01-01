"""
Conversion of the public view of a structure to CERIF.
"""
import re

from rdflib import DCTERMS, Graph, URIRef

from app.mapping import cerif
from app.mapping.common import (
    Scheme,
    add_identifier,
    add_involvement,
    add_position,
    add_texts,
    new_graph,
)
from app.mapping.iris import PublicIris, national_structure_type_iri, structure_type_iri
from app.models.public.structure import PublicIdentifierType, PublicStructure


def _without_separators(value: str) -> str:
    """Clean up a value, which may be an ISNI in groups of four digits."""
    return re.sub(r"[\s-]", "", value)


_SCHEMES = {
    PublicIdentifierType.ROR: Scheme(
        cerif.ROR_IDENTIFIER, cerif.ROR_ID, "https://ror.org/",
        re.compile(r"0[0-9a-hjkmnp-tv-z]{6}(0[2-9]|[1-8][0-9]|9[0-8])"), _without_separators,
    ),
    PublicIdentifierType.ISNI: Scheme(
        cerif.ISNI_IDENTIFIER, cerif.ISNI_ID, "https://isni.org/isni/",
        re.compile(r"[0-9]{15}[0-9X]"), _without_separators,
    ),
    PublicIdentifierType.WIKIDATA: Scheme(
        cerif.WIKIDATA_AGENT_IDENTIFIER, cerif.WIKIDATA_ID, "https://www.wikidata.org/wiki/",
        re.compile(r"Q[0-9]+"), _without_separators,
    ),
}


def to_triples(structure: PublicStructure, iris: PublicIris) -> Graph:
    """
    Convert the public view of a structure

    :param structure: the public view; nothing else is accepted
    :param iris: builder of public IRIs
    :return: the content of the named graph of the structure, which has the same IRI
    """
    if not isinstance(structure, PublicStructure):
        raise TypeError("Only the public view of a structure can be converted")
    graph, subject = new_graph(iris.build(structure.ref), cerif.ORGANISATION_UNIT)
    _add_types(graph, subject, structure)
    add_texts(graph, subject, cerif.NAME, structure.names)
    add_texts(graph, subject, cerif.ACRONYM, structure.acronyms)
    add_texts(graph, subject, cerif.DESCRIPTION, structure.descriptions)
    for identifier in structure.identifiers:
        add_identifier(
            graph, subject, identifier.type.value, identifier.value, _SCHEMES.get(identifier.type)
        )
    for inclusion in structure.part_of:
        # isPartOf cannot carry dates: with an end date, it would state something untrue
        if inclusion.end_date is None:
            graph.add((subject, cerif.IS_PART_OF, URIRef(iris.build(inclusion.target))))
    for membership in structure.member_of:
        node = add_involvement(
            graph, cerif.MEMBERSHIP, subject, URIRef(iris.build(membership.target)),
            membership.start_date, membership.end_date,
        )
        add_position(graph, node, membership.position)
    return graph


def _add_types(graph: Graph, subject: URIRef, structure: PublicStructure) -> None:
    """CERIF has no term for the type of a structure: the one exception to CERIF."""
    if structure.kind:
        graph.add((subject, DCTERMS.type, URIRef(structure_type_iri(structure.kind))))
    if structure.national_type:
        iri = national_structure_type_iri(structure.national_type)
        graph.add((subject, DCTERMS.type, URIRef(iri)))
