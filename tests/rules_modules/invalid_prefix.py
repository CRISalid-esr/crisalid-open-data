"""Invalid: adds a condition without a prefix"""


def register(registry):
    """Register the overrides"""
    registry.condition("structure", "STRUCT-99")(lambda s, c: True)
