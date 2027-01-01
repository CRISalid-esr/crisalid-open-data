"""Replaces the public view of structures with one that adds a link of its own"""
from app.models.public.base import EntityRef
from app.models.public.structure import PublicInclusion
from app.rules.defaults.structures import structure_view


def register(registry):
    """Register the overrides"""
    @registry.view("structure")
    def _view(structure):
        view = structure_view(structure)
        forged = PublicInclusion(target=EntityRef(
            kind="structure", identifier="99999999-9999-4999-8999-999999999999"
        ))
        return view.model_copy(update={"part_of": view.part_of + (forged,)})
