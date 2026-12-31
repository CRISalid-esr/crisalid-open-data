"""
SPARQL queries, shared by all the stores.
"""
import re
from typing import Dict

from rdflib import DCTERMS, RDF, Literal, URIRef

from app.mapping import cerif
from app.models.public.structure import PublicIdentifierType, StructureScope

LIST_GRAPHS = "SELECT DISTINCT ?g WHERE { GRAPH ?g { ?s ?p ?o } }"

DEAD_LINK = "link-without-graph"
INTERNAL_ADDRESS = "internal-structure-without-public-id"
LOCAL_IDENTIFIER = "identifier-of-unexpected-type"
UNKNOWN_PROPERTY = "property-outside-model"

_PUBLIC_ID = "^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$"


def graph_exists(iri: str) -> str:
    """Query with one row if the named graph exists."""
    return f"SELECT ?s WHERE {{ GRAPH {URIRef(iri).n3()} {{ ?s ?p ?o }} }} LIMIT 1"


def graphs_mentioning(iri: str) -> str:
    """Query for the other graphs that have an IRI as an object."""
    node = URIRef(iri).n3()
    return f"SELECT DISTINCT ?g WHERE {{ GRAPH ?g {{ ?s ?p {node} }} FILTER(?g != {node}) }}"


def forbidden_data(base_iri: str) -> Dict[str, str]:
    """
    Queries for the graphs that hold forbidden data. They rely neither on the rules nor on
    the conversion, since they are there to catch a mistake in either.

    :param base_iri: base of the public addresses
    :return: one query per check, by name
    """
    base = _text(f"{base_iri}/")
    types = "|".join(re.escape(item.value) for item in PublicIdentifierType)
    prefix = _text(f"^({types}):.")
    bad_address = " || ".join(_is_bad_address(name, base_iri) for name in ("?g", "?s", "?o"))
    return {
        DEAD_LINK: f"""
            SELECT DISTINCT ?g WHERE {{
              GRAPH ?g {{ ?s ?p ?o }}
              FILTER(isIRI(?o) && STRSTARTS(STR(?o), {base}))
              FILTER NOT EXISTS {{ GRAPH ?o {{ ?s2 ?p2 ?o2 }} }}
            }}""",
        INTERNAL_ADDRESS: f"""
            SELECT DISTINCT ?g WHERE {{ GRAPH ?g {{ ?s ?p ?o }} FILTER({bad_address}) }}""",
        LOCAL_IDENTIFIER: f"""
            SELECT DISTINCT ?g WHERE {{
              GRAPH ?g {{ ?s {cerif.LOCAL_ID.n3()} ?value }}
              FILTER(!REGEX(STR(?value), {prefix}))
            }}""",
        UNKNOWN_PROPERTY: f"""
            SELECT DISTINCT ?g WHERE {{
              GRAPH ?g {{ ?s ?p ?o }}
              FILTER(!STRSTARTS(STR(?p), {_text(cerif.CERIF)})
                && !STRSTARTS(STR(?p), {_text(RDF)}) && ?p != {DCTERMS.type.n3()})
            }}""",
    }


def is_forbidden_address(iri: str, base_iri: str) -> bool:
    """Tell whether an IRI designates an internal structure by something else than a UUID."""
    prefix = _internal_prefix(base_iri)
    return iri.startswith(prefix) and not re.search(_PUBLIC_ID, iri.removeprefix(prefix))


def _is_bad_address(variable: str, base_iri: str) -> str:
    """The same test as `is_forbidden_address`, in SPARQL."""
    prefix = _text(_internal_prefix(base_iri))
    return (
        f"(isIRI({variable}) && STRSTARTS(STR({variable}), {prefix})"
        f" && !REGEX(STRAFTER(STR({variable}), {prefix}), {_text(_PUBLIC_ID)}))"
    )


def _internal_prefix(base_iri: str) -> str:
    return f"{base_iri}/{StructureScope.INTERNAL.value}/"


def _text(value: str) -> str:
    return Literal(str(value)).n3()
