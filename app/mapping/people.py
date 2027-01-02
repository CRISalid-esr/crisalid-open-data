"""
Conversion of the public view of a person to CERIF.
"""
import re
from typing import Iterable

from rdflib import RDF, BNode, Graph, URIRef

from app.mapping import cerif
from app.mapping.common import (
    Scheme,
    add_identifier,
    add_involvement,
    add_position,
    add_texts,
    new_graph,
)
from app.mapping.iris import PublicIris
from app.models.public.person import (
    PublicPerson,
    PublicPersonIdentifierType,
    PublicPersonName,
    PublicResponsibility,
)

_SCHEMES = {
    # The ranges are those of the CERIF datatype ORCID_iD, at the recorded commit. The
    # checksum is not verified.
    PublicPersonIdentifierType.ORCID: Scheme(
        cerif.ORCID_IDENTIFIER, cerif.ORCID_ID, "https://orcid.org/",
        re.compile(
            r"0000-000((1-[5-9]|2-[0-9]|3-[0-4])[0-9]{3}-[0-9]{3}[0-9X]|3-5000-0001)"
            r"|0009-00(0[0-9]-[0-9]{4}-[0-9]{3}[0-9X]|10-0000-0000)"
        ),
        str.strip,
    ),
}


def to_triples(person: PublicPerson, iris: PublicIris) -> Graph:
    """
    Convert the public view of a person

    :param person: the public view; nothing else is accepted
    :param iris: builder of public IRIs
    :return: the content of the named graph of the person, which has the same IRI
    """
    if not isinstance(person, PublicPerson):
        raise TypeError("Only the public view of a person can be converted")
    graph, subject = new_graph(iris.build(person.ref), cerif.PERSON)
    _add_name(graph, subject, person.name)
    for identifier in person.identifiers:
        add_identifier(
            graph, subject, identifier.type.value, identifier.value, _SCHEMES.get(identifier.type)
        )
    # Links that are equal once in the public view are written once
    for membership in dict.fromkeys(person.memberships):
        add_involvement(
            graph, cerif.MEMBERSHIP, subject, URIRef(iris.build(membership.target)),
            membership.start_date, membership.end_date,
        )
    for employment in dict.fromkeys(person.employments):
        node = add_involvement(
            graph, cerif.EMPLOYMENT, subject, URIRef(iris.build(employment.target)),
            employment.start_date, employment.end_date,
        )
        add_position(graph, node, employment.position.value if employment.position else None)
    _add_responsibilities(graph, subject, person.responsibilities, iris)
    return graph


def _add_responsibilities(
        graph: Graph, subject: URIRef, responsibilities: Iterable[PublicResponsibility],
        iris: PublicIris,
) -> None:
    # The source gives titles in no particular order, which makes no difference in triples
    distinct = {
        (item.target, item.code, item.start_date, item.end_date, frozenset(item.titles)): item
        for item in responsibilities
    }
    for responsibility in distinct.values():
        node = add_involvement(
            graph, cerif.RESPONSIBILITY, subject, URIRef(iris.build(responsibility.target)),
            responsibility.start_date, responsibility.end_date,
        )
        # The class that CERIF defines: no store is expected to infer it
        graph.add((node, RDF.type, cerif.INVOLVEMENT))
        add_position(graph, node, responsibility.code.value, responsibility.titles)


def _add_name(graph: Graph, subject: URIRef, name: PublicPersonName) -> None:
    node = BNode()
    graph.add((subject, cerif.HAS_PERSON_NAME, node))
    graph.add((node, RDF.type, cerif.PERSON_NAME))
    if name.display_name:
        add_texts(graph, node, cerif.DISPLAY_NAME, [name.display_name])
    add_texts(graph, node, cerif.FIRST_NAMES, name.first_names)
    add_texts(graph, node, cerif.FAMILY_NAMES, name.family_names)
