"""Invalid: uses a reserved identifier"""


def register(registry):
    """Register the overrides"""
    registry.condition("structure", "CORE-STRUCT-01")(lambda s, c: True)
