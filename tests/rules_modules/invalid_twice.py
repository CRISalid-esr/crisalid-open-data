"""Invalid: registers the same condition twice"""


def register(registry):
    """Register the overrides"""
    for _ in range(2):
        registry.condition("structure", "P1-STRUCT-10")(lambda s, c: True)
