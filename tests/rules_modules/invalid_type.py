"""Invalid: registers a condition for an unknown type"""


def register(registry):
    """Register the overrides"""
    registry.condition("structures", "P1-STRUCT-10")(lambda s, c: True)
