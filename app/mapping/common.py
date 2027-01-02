"""
What the conversions of all entity types share.
"""
import re
from dataclasses import dataclass
from datetime import date
from typing import Callable, Iterable, Optional, Tuple

from loguru import logger
from rdflib import RDF, XSD, BNode, Graph, Literal, URIRef

from app.mapping import cerif
from app.models.public.base import PublicLiteral

_LANGUAGE_TAG = re.compile(r"[a-z]{2,3}(-[a-z0-9]{1,8})*", re.IGNORECASE)
_UNDETERMINED_LANGUAGE = "und"
# Not a registered language: the knowledge graph writes it for "undetermined"
_SOURCE_UNDETERMINED_LANGUAGE = "ul"


@dataclass(frozen=True)
class Scheme:
    """An identifier scheme with a CERIF class of its own. Its values are written as URLs."""
    rdf_class: URIRef
    predicate: URIRef
    prefix: str
    form: re.Pattern[str]  # of the value without its prefix, once cleaned up
    clean: Callable[[str], str]


def new_graph(iri: str, rdf_class: URIRef) -> Tuple[Graph, URIRef]:
    """Create the named graph of an entity, which has the same IRI, and state its class."""
    subject = URIRef(iri)
    graph = Graph(identifier=subject)
    graph.bind("cerif", cerif.CERIF)
    graph.add((subject, RDF.type, rdf_class))
    return graph, subject


def add_texts(
        graph: Graph, subject: URIRef | BNode, predicate: URIRef, texts: Iterable[PublicLiteral]
) -> None:
    """Add texts with their languages, except blank ones."""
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


def add_identifier(
        graph: Graph, subject: URIRef, name: str, value: str, scheme: Optional[Scheme]
) -> None:
    """
    Add an identifier, unless it does not have the form that its scheme requires

    :param graph: the graph to fill
    :param subject: the entity
    :param name: name of the scheme
    :param value: the bare value, or a URL
    :param scheme: how to write it, if CERIF has a class for it
    """
    if scheme:
        bare = scheme.clean(value.rstrip("/").rsplit("/", 1)[-1])
        if not scheme.form.fullmatch(bare):
            logger.warning("Invalid {} identifier left out of {}", name, subject)
            return
        rdf_class, predicate, value = scheme.rdf_class, scheme.predicate, scheme.prefix + bare
    else:
        # CERIF has no property for the scheme, which is written as a prefix
        rdf_class, predicate = cerif.LOCAL_AGENT_IDENTIFIER, cerif.LOCAL_ID
        value = f"{name}:{value}"
    node = BNode()
    graph.add((subject, cerif.HAS_IDENTIFIER, node))
    graph.add((node, RDF.type, rdf_class))
    graph.add((node, predicate, Literal(value)))


def add_involvement(  # pylint: disable=too-many-arguments,too-many-positional-arguments
        graph: Graph, rdf_class: URIRef, subject: URIRef, target: URIRef,
        start_date: Optional[date], end_date: Optional[date],
) -> BNode:
    """
    Add a dated link of an entity to another, such as a membership

    :param graph: the graph to fill, that of the entity
    :param rdf_class: nature of the link
    :param subject: the entity, which owns the link
    :param target: the other entity
    :param start_date: first day, if known
    :param end_date: last day, if known
    :return: the node of the link
    """
    node = BNode()
    graph.add((node, RDF.type, rdf_class))
    graph.add((node, cerif.HAS_ACTOR, subject))
    graph.add((node, cerif.INVOLVES_ACTOR_IN, target))
    if start_date or end_date:
        dates = BNode()
        graph.add((node, cerif.HAS_DATE_RANGE, dates))
        graph.add((dates, RDF.type, cerif.DATE_RANGE))
        _add_date(graph, dates, cerif.START_DATE, start_date)
        _add_date(graph, dates, cerif.END_DATE, end_date)
    return node


def _add_date(graph: Graph, node: BNode, predicate: URIRef, value: Optional[date]) -> None:
    if value:
        graph.add((node, predicate, Literal(value.isoformat(), datatype=XSD.date)))


def add_position(
        graph: Graph, involvement: BNode, code: Optional[str],
        titles: Iterable[PublicLiteral] = (),
) -> None:
    """Add the position held through a link, with its titles, if there is a code."""
    if code:
        position = BNode()
        graph.add((involvement, cerif.HAS_POSITION, position))
        graph.add((position, RDF.type, cerif.POSITION))
        graph.add((position, cerif.POSITION_CODE, Literal(code)))
        add_texts(graph, position, cerif.POSITION_TITLE, titles)
