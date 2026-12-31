"""
Conversion of the public view of a structure to CERIF.
"""
import re
from datetime import date
from typing import Iterable, Optional

from loguru import logger
from rdflib import DCTERMS, RDF, XSD, BNode, Graph, Literal, URIRef

from app.mapping import cerif
from app.mapping.iris import PublicIris, national_structure_type_iri, structure_type_iri
from app.models.public.structure import (
    PublicIdentifier,
    PublicIdentifierType,
    PublicLiteral,
    PublicMembership,
    PublicStructure,
)

_LANGUAGE_TAG = re.compile(r"[a-z]{2,3}(-[a-z0-9]{1,8})*", re.IGNORECASE)
_UNDETERMINED_LANGUAGE = "und"
# Not a registered language: the knowledge graph writes it for "undetermined"
_SOURCE_UNDETERMINED_LANGUAGE = "ul"

# Identifiers with a class of their own: class, property, URL prefix and form of the value
_DEDICATED = {
    PublicIdentifierType.ROR: (
        cerif.ROR_IDENTIFIER, cerif.ROR_ID, "https://ror.org/",
        re.compile(r"0[0-9a-hjkmnp-tv-z]{6}(0[2-9]|[1-8][0-9]|9[0-8])"),
    ),
    PublicIdentifierType.ISNI: (
        cerif.ISNI_IDENTIFIER, cerif.ISNI_ID, "https://isni.org/isni/",
        re.compile(r"[0-9]{15}[0-9X]"),
    ),
    PublicIdentifierType.WIKIDATA: (
        cerif.WIKIDATA_AGENT_IDENTIFIER, cerif.WIKIDATA_ID, "https://www.wikidata.org/wiki/",
        re.compile(r"Q[0-9]+"),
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
    subject = URIRef(iris.build(structure.ref))
    graph = Graph(identifier=subject)
    graph.bind("cerif", cerif.CERIF)
    graph.add((subject, RDF.type, cerif.ORGANISATION_UNIT))
    _add_types(graph, subject, structure)
    _add_texts(graph, subject, cerif.NAME, structure.names)
    _add_texts(graph, subject, cerif.ACRONYM, structure.acronyms)
    _add_texts(graph, subject, cerif.DESCRIPTION, structure.descriptions)
    for identifier in structure.identifiers:
        _add_identifier(graph, subject, identifier)
    for inclusion in structure.part_of:
        # isPartOf cannot carry dates: with an end date, it would state something untrue
        if inclusion.end_date is None:
            graph.add((subject, cerif.IS_PART_OF, URIRef(iris.build(inclusion.target))))
    for membership in structure.member_of:
        _add_membership(graph, subject, membership, URIRef(iris.build(membership.target)))
    return graph


def _add_types(graph: Graph, subject: URIRef, structure: PublicStructure) -> None:
    """CERIF has no term for the type of a structure: the one exception to CERIF."""
    if structure.kind:
        graph.add((subject, DCTERMS.type, URIRef(structure_type_iri(structure.kind))))
    if structure.national_type:
        iri = national_structure_type_iri(structure.national_type)
        graph.add((subject, DCTERMS.type, URIRef(iri)))


def _add_texts(
        graph: Graph, subject: URIRef, predicate: URIRef, texts: Iterable[PublicLiteral]
) -> None:
    for text in texts:
        if text.value.strip():
            graph.add((subject, predicate, Literal(text.value, lang=_language(text.language))))


def _language(language: Optional[str]) -> str:
    """Return a valid language tag: `und` if the language is missing or invalid."""
    if not language or not _LANGUAGE_TAG.fullmatch(language):
        return _UNDETERMINED_LANGUAGE
    if language.split("-")[0].lower() == _SOURCE_UNDETERMINED_LANGUAGE:
        return _UNDETERMINED_LANGUAGE
    return language


def _add_identifier(graph: Graph, subject: URIRef, identifier: PublicIdentifier) -> None:
    if identifier.type in _DEDICATED:
        rdf_class, predicate, prefix, form = _DEDICATED[identifier.type]
        # The source may hold the bare value, a URL, or an ISNI in groups of four digits
        bare = re.sub(r"[\s-]", "", identifier.value.rstrip("/").rsplit("/", 1)[-1])
        if not form.fullmatch(bare):
            logger.warning("Invalid {} identifier left out of {}", identifier.type.value, subject)
            return
        value = prefix + bare
    else:
        # CERIF has no property for the scheme, which is written as a prefix
        rdf_class, predicate = cerif.LOCAL_AGENT_IDENTIFIER, cerif.LOCAL_ID
        value = f"{identifier.type.value}:{identifier.value}"
    node = BNode()
    graph.add((subject, cerif.HAS_IDENTIFIER, node))
    graph.add((node, RDF.type, rdf_class))
    graph.add((node, predicate, Literal(value)))


def _add_membership(
        graph: Graph, subject: URIRef, membership: PublicMembership, target: URIRef
) -> None:
    node = BNode()
    graph.add((node, RDF.type, cerif.MEMBERSHIP))
    graph.add((node, cerif.HAS_ACTOR, subject))
    graph.add((node, cerif.INVOLVES_ACTOR_IN, target))
    if membership.start_date or membership.end_date:
        dates = BNode()
        graph.add((node, cerif.HAS_DATE_RANGE, dates))
        graph.add((dates, RDF.type, cerif.DATE_RANGE))
        _add_date(graph, dates, cerif.START_DATE, membership.start_date)
        _add_date(graph, dates, cerif.END_DATE, membership.end_date)
    if membership.position:
        position = BNode()
        graph.add((node, cerif.HAS_POSITION, position))
        graph.add((position, RDF.type, cerif.POSITION))
        graph.add((position, cerif.POSITION_CODE, Literal(membership.position)))


def _add_date(graph: Graph, node: BNode, predicate: URIRef, value: Optional[date]) -> None:
    if value:
        graph.add((node, predicate, Literal(value.isoformat(), datatype=XSD.date)))
