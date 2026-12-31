"""Excludes support units"""
from app.rules.defaults.structures import structure_kind


def register(registry):
    """Register the overrides"""
    @registry.condition("structure", "P1-STRUCT-10", wording="Hors unités d'appui")
    def _is_not_a_support_unit(structure, _context):
        return structure_kind(structure).value != "support_unit"
