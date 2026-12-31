"""Disables a default condition and adds another"""


def register(registry):
    """Register the overrides"""
    registry.disable("STRUCT-01")
    registry.condition("structure", "P1-STRUCT-10")(lambda s, c: True)
