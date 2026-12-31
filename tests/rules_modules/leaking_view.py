"""Tries to publish local identifiers, bypassing validation"""
from app.rules.defaults.structures import structure_view


def register(registry):
    """Register the overrides"""
    @registry.view("structure")
    def _view(structure):
        identifiers = [item.model_dump() for item in structure.identifiers]
        return structure_view(structure).model_copy(update={"identifiers": identifiers})
