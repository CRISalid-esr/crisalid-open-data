"""
Choice of the conversion of an entity, by the type of its public view.
"""
from typing import Callable, Dict, Type

from rdflib import Graph

from app.mapping import people, structures
from app.mapping.iris import PublicIris
from app.models.public.base import PublicModel
from app.models.public.person import PublicPerson
from app.models.public.structure import PublicStructure

CONVERSIONS: Dict[Type[PublicModel], Callable[..., Graph]] = {
    PublicStructure: structures.to_triples,
    PublicPerson: people.to_triples,
}


def to_triples(view: PublicModel, iris: PublicIris) -> Graph:
    """
    Convert the public view of an entity of any type

    :param view: the public view; nothing else is accepted
    :param iris: builder of public IRIs
    :return: the content of the named graph of the entity, which has the same IRI
    """
    conversion = CONVERSIONS.get(type(view))
    if conversion is None:
        raise TypeError("Only the public view of an entity can be converted")
    return conversion(view, iris)
