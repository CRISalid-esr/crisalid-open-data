"""Tries to publish everyone"""


def register(registry):
    """Register the overrides"""
    registry.condition("person", "PERS-01")(lambda person, context: True)
