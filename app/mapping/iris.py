"""
Public IRIs. This is the only place where they are built or read back.
"""
import re
from urllib.parse import quote, unquote

from pydantic import ValidationError

from app.models.public.structure import (
    NationalStructureType,
    StructureKind,
    StructureRef,
    StructureScope,
)

# Shared by all institutions, so that the same query works on every endpoint.
# Published IRIs must never change: this is a constant on purpose, not a setting.
TYPE_NAMESPACE = "https://crisalid.org/ns/"
STRUCTURE_TYPE_LIST = "structure-type"
NATIONAL_STRUCTURE_TYPE_LIST = "national-structure-type"

_ILLEGAL = r"\s?#<>\"{}|\\^`"
_BASE_IRI = re.compile(rf"https?://[^{_ILLEGAL}/@:][^{_ILLEGAL}/@]*(/[^{_ILLEGAL}]*)?")


class InvalidIriError(ValueError):
    """Raised for an IRI that this service has not built."""


def normalize_base_iri(base: str) -> str:
    """
    Check the base of public IRIs and remove its trailing slash

    :param base: an absolute http or https IRI, without query or fragment
    :return: the base, without a trailing slash
    """
    if not _BASE_IRI.fullmatch(base):
        raise ValueError(
            "PUBLIC_BASE_IRI must be an absolute http or https IRI without query or fragment"
        )
    return base.rstrip("/")


def structure_type_iri(kind: StructureKind) -> str:
    """IRI of a kind of structure, the same for every institution."""
    return f"{TYPE_NAMESPACE}{STRUCTURE_TYPE_LIST}/{kind.value}"


def national_structure_type_iri(national_type: NationalStructureType) -> str:
    """IRI of a national type of structure, the same for every institution."""
    return f"{TYPE_NAMESPACE}{NATIONAL_STRUCTURE_TYPE_LIST}/{national_type.value}"


class PublicIris:
    """Builds and reads back the IRIs of the objects published by an institution."""

    def __init__(self, base: str):
        self._base = normalize_base_iri(base)

    @property
    def base(self) -> str:
        """Base of the IRIs, without a trailing slash."""
        return self._base

    def build(self, ref: StructureRef) -> str:
        """
        Build the IRI of a structure, which is also that of its named graph

        :param ref: reference to the structure
        :return: the IRI
        """
        return f"{self._base}/{ref.scope.value}/{quote(ref.identifier, safe='')}"

    def parse(self, iri: str) -> StructureRef:
        """
        Read back an IRI built by this service

        :param iri: the IRI
        :return: the reference it was built from
        :raises InvalidIriError: if the IRI is not one that this service builds
        """
        prefix = f"{self._base}/"
        scope, _, segment = iri.removeprefix(prefix).partition("/")
        try:
            ref = StructureRef(scope=StructureScope(scope), identifier=unquote(segment))
        except (ValidationError, ValueError) as error:
            raise InvalidIriError(f"Not an IRI of this service: {iri}") from error
        # Building it again catches a foreign base, extra segments and other encodings
        if self.build(ref) != iri:
            raise InvalidIriError(f"Not an IRI of this service: {iri}")
        return ref
