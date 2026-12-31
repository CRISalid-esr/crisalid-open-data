"""Replaces the public view of structures"""
from app.rules.defaults.structures import structure_view


def register(registry):
    """Register the overrides"""
    @registry.view("structure")
    def _view(structure):
        return structure_view(structure).model_copy(update={"descriptions": ()})
