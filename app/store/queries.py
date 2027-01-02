"""
SPARQL queries, shared by all the stores.
"""
import re
from typing import Dict, List

from rdflib import DCTERMS, RDF, Literal, URIRef

from app.mapping import cerif
from app.models.public.base import INTERNAL_KINDS
from app.models.public.person import PublicPersonIdentifierType, ResponsibilityCode
from app.models.public.structure import PublicIdentifierType

LIST_GRAPHS = "SELECT DISTINCT ?g WHERE { GRAPH ?g { ?s ?p ?o } }"

DEAD_LINK = "link-without-graph"
INTERNAL_ADDRESS = "internal-entity-without-public-id"
LOCAL_IDENTIFIER = "identifier-of-unexpected-type"
UNKNOWN_PROPERTY = "property-outside-model"
WRONG_OWNER = "link-in-the-graph-of-another-entity"
WRONG_RESPONSIBILITY = "responsibility-of-unexpected-code"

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
    types = "|".join(sorted(
        re.escape(item.value) for item in (*PublicIdentifierType, *PublicPersonIdentifierType)
    ))
    prefix = _text(f"^({types}):.")
    links = ", ".join(
        item.n3() for item in (cerif.MEMBERSHIP, cerif.EMPLOYMENT, cerif.RESPONSIBILITY)
    )
    codes = ", ".join(_text(item.value) for item in ResponsibilityCode)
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
        # The actor of a link is its owner, whose graph holds it
        WRONG_OWNER: f"""
            SELECT DISTINCT ?g WHERE {{
              GRAPH ?g {{
                ?link a ?class
                OPTIONAL {{ ?link {cerif.HAS_ACTOR.n3()} ?actor }}
              }}
              FILTER(?class IN ({links}))
              FILTER(!BOUND(?actor) || ?actor != ?g)
            }}""",
        # Other links have positions too, whose codes come from other lists
        WRONG_RESPONSIBILITY: f"""
            SELECT DISTINCT ?g WHERE {{
              GRAPH ?g {{
                ?link a {cerif.RESPONSIBILITY.n3()}
                OPTIONAL {{
                  ?link {cerif.HAS_POSITION.n3()} ?position
                  OPTIONAL {{ ?position {cerif.POSITION_CODE.n3()} ?code }}
                }}
              }}
              FILTER(!BOUND(?code) || STR(?code) NOT IN ({codes}))
            }}""",
    }


def is_forbidden_address(iri: str, base_iri: str) -> bool:
    """Tell whether an IRI designates an internal entity by something else than a UUID."""
    return any(
        iri.startswith(prefix) and not re.search(_PUBLIC_ID, iri.removeprefix(prefix))
        for prefix in _internal_prefixes(base_iri)
    )


def _is_bad_address(variable: str, base_iri: str) -> str:
    """The same test as `is_forbidden_address`, in SPARQL."""
    return " || ".join(
        f"(isIRI({variable}) && STRSTARTS(STR({variable}), {prefix})"
        f" && !REGEX(STRAFTER(STR({variable}), {prefix}), {_text(_PUBLIC_ID)}))"
        for prefix in map(_text, _internal_prefixes(base_iri))
    )


def _internal_prefixes(base_iri: str) -> List[str]:
    return sorted(f"{base_iri}/{kind.value}/" for kind in INTERNAL_KINDS)


def _text(value: str) -> str:
    return Literal(str(value)).n3()
