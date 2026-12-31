"""Invalid: disables an unknown identifier"""


def register(registry):
    """Register the overrides"""
    registry.disable("STRUCT-99")
