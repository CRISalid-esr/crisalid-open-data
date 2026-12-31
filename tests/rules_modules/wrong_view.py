"""Returns the source itself instead of a public view"""


def register(registry):
    """Register the overrides"""
    registry.view("structure")(lambda structure: structure)
