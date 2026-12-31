"""Adds conditions that misbehave"""


def register(registry):
    """Register the overrides"""
    @registry.condition("structure", "P1-STRUCT-10")
    def _raises(structure, _context):
        if structure.national_type == "UMR":
            raise RuntimeError(f"about {structure.uid}")
        return True

    @registry.condition("structure", "P1-STRUCT-11")
    def _returns_nothing(_structure, _context):
        pass
