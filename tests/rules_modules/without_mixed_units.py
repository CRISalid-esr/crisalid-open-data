"""Excludes mixed research units"""


def register(registry):
    """Register the overrides"""
    @registry.condition("structure", "P1-STRUCT-10", wording="Hors UMR")
    def _is_not_a_mixed_unit(structure, _context):
        return structure.national_type != "UMR"
