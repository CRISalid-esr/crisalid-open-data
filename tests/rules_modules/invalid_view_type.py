"""Invalid: registers a view for an unknown type"""


def register(registry):
    """Register the overrides"""
    registry.view("structures")(lambda s: s)
