"""Adds a condition about a structure that no link leads to"""


def register(registry):
    """Register the overrides"""
    @registry.condition("structure", "P1-STRUCT-10")
    def _stranger_is_published(_structure, context):
        return context.is_published("structure", "local-STRANGER") or True
